"""The answering pipeline, step by step in the order of design contract
Section 6. Yields the SSE events of POST /chat (Section 5)."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from app.models.api import (
    ChatFinal,
    ChatRequest,
    Followup,
    HistoryItem,
    MetaEvent,
    Source,
    StateEvent,
    TokenEvent,
)
from app.pipeline import citation_checker, evidence_gate, fact_matcher, referral, reranker, retriever
from app.pipeline.generator import NO_ANSWER, AnswerGenerator, Stopped, separator
from app.pipeline.replies import REPLIES
from app.pipeline.types import (
    PROFILE_FIELDS,
    AnswerLanguage,
    FactCandidate,
    Passage,
    Profile,
    profile_missing,
)
from app.pipeline.understand import QuestionUnderstanding, Understanding
from app.services.auth import User
from app.services.db import Database
from app.services.embeddings import Embedder
from app.services.logging import LogEntry, create_conversation, write_log, write_messages

log = logging.getLogger(__name__)
BAHRAIN = ZoneInfo("Asia/Bahrain")
MAX_MAJORS = 3  # compared in one question

Event = tuple[str, BaseModel]


def today() -> date:
    return datetime.now(BAHRAIN).date()


def answer_language(understanding: Understanding, ui_language: str) -> AnswerLanguage:
    if understanding.language in ("en", "ar"):
        return understanding.language
    return "ar" if ui_language == "ar" else "en"


@dataclass
class Outcome:
    """What the pipeline decided, before it is logged and sent as final."""

    path: str
    answer: str
    headline: str | None = None
    sources: list[Source] | None = None
    followup: Followup | None = None
    office_id: UUID | None = None  # the referral office
    refer: bool = False
    office: bool = False  # an answer that leaves something open and gives the office for it
    reason: str = "unsure"  # why, a key of referral.REASONS
    passages: list[Passage] = field(default_factory=list)  # kept passages, on the rag path
    general: bool = False  # answer for every case (the student declined a detail)


class Pipeline:
    def __init__(
        self,
        db: Database,
        embedder: Embedder,
        understand: QuestionUnderstanding,
        generator: AnswerGenerator,
    ):
        self.db = db
        self.embedder = embedder
        self.understand = understand
        self.generator = generator

    async def embed(self, texts: list[str]) -> list[list[float]] | None:
        try:
            return await asyncio.to_thread(self.embedder.embed, texts)
        except Exception as error:  # noqa: BLE001 - any failure of the embedding API falls back (NFR8)
            log.warning("Embedding failed, falling back: %s", error)
            return None

    async def run(
        self, request: ChatRequest, user: User | None, conversation_id: UUID | None
    ) -> AsyncIterator[Event]:
        started = time.monotonic()
        entry = LogEntry(question=request.question)
        language: AnswerLanguage = "ar" if request.ui_language == "ar" else "en"
        understood_language = language
        outcome: Outcome | None = None
        yield "state", StateEvent()

        try:
            settings = await self.db.settings()
            async with self.db.connection() as connection:
                saved = await load_profile(connection, user)
                terms = await (
                    await connection.execute(
                        "select code, name_en, name_ar, starts_on, ends_on from public.terms order by starts_on"
                    )
                ).fetchall()

            # 1. Question Understanding
            day = today()
            understanding = await self.understand(
                request.question, request.history, terms, day, settings["small_model"]
            )
            entry.models.append(settings["small_model"])
            entry.rewritten_question = understanding.question
            entry.language = understanding.language
            understood_language = understanding.language
            language = answer_language(understanding, request.ui_language)
            # The saved profile first, then details stated in this conversation.
            profile: Profile = {**understanding.profile(), **saved}
            not_to_ask = referral.asked_fields([h.content for h in request.history if h.sender == "faris"])
            if understanding.declined_field:
                not_to_ask.add(understanding.declined_field)

            if understanding.topic in REPLIES:
                # A greeting or a question about Faris: a reply the team wrote, with no search.
                outcome = Outcome(path="fact", answer=REPLIES[understanding.topic][language])
            elif understanding.topic == "chat":
                # Light talk. It is logged like the replies, with the model that wrote it.
                text = await self.generator.chat(
                    understanding.question, request.history, language, settings["small_model"]
                )
                outcome = Outcome(path="fact", answer=text or REPLIES["greeting"][language])
            # 5(a) first: no search is needed to refer legal, visa, personal or out of scope questions.
            elif understanding.topic in evidence_gate.REFER_TOPICS:
                outcome = Outcome(path="referral", answer="", refer=True, reason=understanding.topic)
                async with self.db.connection() as connection:
                    outcome.office_id = await referral.topic_office(connection, understanding.topic)
            else:
                outcome = await self.search_and_decide(
                    understanding, profile, not_to_ask, terms, day, settings, language, entry
                )
            if outcome.path == "rag":
                yield "meta", MetaEvent(path="rag")
                streamed: list[str] = []
                async for sentence in self.answer(
                    understanding, outcome, settings, language, entry, started, streamed, request.history, day
                ):
                    yield "token", TokenEvent(text=sentence)
            else:
                yield "meta", MetaEvent(path="referral" if outcome.refer else outcome.path)
        except Exception:
            log.exception("The answering pipeline failed")
            outcome = Outcome(path="error", answer=referral.ERROR_ANSWER[language])
            yield "meta", MetaEvent(path="error")

        final = await self.finish(
            outcome, understood_language, language, user, conversation_id, entry, started, request
        )
        yield "final", final

    async def search_and_decide(
        self,
        understanding: Understanding,
        profile: Profile,
        not_to_ask: set[str],
        terms: list[dict[str, Any]],
        day: date,
        settings: dict[str, Any],
        language: AnswerLanguage,
        entry: LogEntry,
    ) -> Outcome:
        # What the question needs to know first: "What electives can I take?" has no answer without a major.
        majors = understanding.programs or ([profile["major"]] if profile.get("major") else [])
        if understanding.needs_major and not majors and "major" not in not_to_ask:
            return followup_outcome("major", language)

        # 2. Fact Matcher. An Arabic question is searched in English as well.
        questions = list(dict.fromkeys([understanding.question, understanding.question_en]))
        general_question = retriever.without_major(understanding.question_en) if majors else ""
        embeddings = await self.embed(questions + [general_question] * bool(general_question))
        general_embedding = embeddings.pop() if embeddings and general_question else None
        current_term = next((t["code"] for t in terms if t["starts_on"] <= day <= t["ends_on"]), None)
        async with self.db.connection() as connection:
            candidates: list[FactCandidate] = []
            for embedding in embeddings or [None]:
                candidates += await fact_matcher.candidates(
                    connection, embedding, understanding.question, profile, understanding.term_code
                )
            if not fact_matcher.about_time(*questions):
                # A fact with a date answers only a question about time.
                candidates = [candidate for candidate in candidates if candidate.event_date is None]
            match = fact_matcher.decide(
                candidates,
                day,
                current_term,
                float(settings["fact_threshold"]),
                float(settings["fact_margin"]),
            )
            entry.top_score = match.top_score
            if match.best is not None:
                ask = [f for f in match.best.missing_fields if f not in not_to_ask]
                if not match.best.missing_fields:
                    entry.fact_id = match.best.fact_id
                    return await fact_outcome(connection, match.best.fact_id, language)
                if ask:
                    return followup_outcome(ask[0], language)
                # The student declined the detail the fact needs: try the passages.

        # 3. Hybrid Retriever (needs the embedding for dense search)
        if embeddings is None:
            return Outcome(path="referral", answer="", refer=True)
        async with self.db.connection() as connection:
            named = await retriever.courses(connection, retriever.course_codes(*questions))
            named += await retriever.overviews(connection, understanding.programs[:MAX_MAJORS])
            searches = [
                await retriever.retrieve(
                    connection,
                    embeddings,
                    understanding.question_en,
                    {**profile, "major": major} if major else profile,
                    int(settings["rrf_k"]),
                )
                for major in majors[:MAX_MAJORS] or [None]
            ]
            general = (
                await retriever.retrieve(
                    connection, [general_embedding], general_question, profile, int(settings["rrf_k"])
                )
                if general_embedding
                else []
            )
        passages = retriever.join(named, searches)
        count = int(settings["passages_k"])
        if majors:
            passages = retriever.with_general(passages, general or passages, count)
        else:
            passages = retriever.without_crowding(passages)
        # 4. Reranker (pass-through in Semester 1)
        kept = reranker.rerank(understanding.question_en, passages, count)
        score = reranker.evidence_score(kept)
        entry.top_score = score
        # 5. Evidence Gate
        # The major is asked for above. A passage of one major can still answer a general question.
        missing = sorted(
            {
                f
                for p in kept
                for f in profile_missing(p.applies_to, profile)
                if f in PROFILE_FIELDS and f != "major"
            }
        )
        gate = evidence_gate.decide(
            understanding.topic, missing, not_to_ask, score, float(settings["evidence_threshold"])
        )
        # The office of the page that is closest to the question. None is the main contact.
        office_id = max(kept, key=lambda passage: passage.dense_similarity).office_id if kept else None
        if gate.action == "followup":
            return followup_outcome(gate.field, language)
        if gate.action == "referral":
            return Outcome(path="referral", answer="", refer=True, office_id=office_id)
        return Outcome(path="rag", answer="", office_id=office_id, passages=kept, general=gate.general)

    async def answer(
        self,
        understanding: Understanding,
        outcome: Outcome,
        settings: dict[str, Any],
        language: AnswerLanguage,
        entry: LogEntry,
        started: float,
        streamed: list[str],
        history: list[HistoryItem],
        day: date,
    ) -> AsyncIterator[str]:
        """6 and 7. Streams checked lines. A line that fails the check is never
        sent. When it is the first one there is no answer, and the student is
        referred. Later ones are left out, and the review queue shows it."""
        passages = outcome.passages
        texts = [f"{p.title_en}\n{p.heading or ''}\n{p.text_en}" for p in passages]
        entry.models.append(settings["large_model"])
        previous = None
        cited = False  # a line with a source was sent
        free = 0
        group = ""  # the markers of a line such as "**Core courses**: [P2]", for the list under it
        try:
            async for sentence in self.generator.sentences(
                understanding.question,
                passages,
                language,
                outcome.general,
                settings["large_model"],
                history=history,
                today=day,
            ):
                if not streamed and sentence.strip() == NO_ANSWER:
                    break
                kind = citation_checker.free_kind(sentence)
                if kind:
                    line = citation_checker.free_line(sentence)
                    if (
                        line is None
                        or free >= citation_checker.MAX_FREE_LINES
                        or (kind == "chat" and not cited)
                    ):
                        continue
                    free += 1
                    outcome.office = outcome.office or kind == "office"
                    sentence = line
                elif citation_checker.only_introduces(sentence):
                    continue
                else:
                    markers = " ".join(f"[P{n}]" for n in citation_checker.cited_in_order(sentence))
                    if sentence.startswith("- ") and not markers and group:
                        sentence, markers = f"{sentence} {group}", group
                    if not sentence.startswith("- "):
                        introduces = citation_checker.MARKER.sub("", sentence).rstrip("* ").endswith(":")
                        group = markers if introduces else ""
                    if not citation_checker.check(sentence, len(passages)) or not citation_checker.supported(
                        sentence, texts
                    ):
                        entry.citation_failed = True
                        if not cited:
                            break
                        continue
                    cited = True
                text = separator(previous, sentence) + sentence
                previous = sentence
                streamed.append(text)
                if entry.first_token_ms is None:
                    entry.first_token_ms = elapsed_ms(started)
                yield text
        except Stopped as stop:
            log.warning("The Answer Generator stopped: %s", stop)
            outcome.refer = True
            entry.citation_failed = bool(streamed)
        if not cited:
            outcome.refer = True
        outcome.answer = "".join(streamed)
        outcome.sources = passage_sources(outcome.answer, passages, language)
        outcome.path = "referral" if outcome.refer else "rag"

    async def finish(
        self,
        outcome: Outcome,
        understood_language: str,
        language: AnswerLanguage,
        user: User | None,
        conversation_id: UUID | None,
        entry: LogEntry,
        started: float,
        request: ChatRequest,
    ) -> ChatFinal:
        """8. Query Logger. The final event is built here so log_id and
        conversation_id are known."""
        referral_details = None
        try:
            if outcome.refer or outcome.office:
                async with self.db.connection() as connection:
                    office = await referral.office(connection, outcome.office_id)
                outcome.office_id = office["id"]
                outcome.path = "referral" if outcome.refer else outcome.path
                referral_details = referral.to_referral(office, language)
                if not outcome.answer:
                    outcome.answer = referral.referral_sentence(outcome.reason, office, language)
        except Exception:
            log.exception("Could not load the referral office")
            outcome = Outcome(path="error", answer=referral.ERROR_ANSWER[language])

        entry.referred_office_id = outcome.office_id if referral_details else None
        entry.total_ms = elapsed_ms(started)
        if entry.first_token_ms is None:
            entry.first_token_ms = entry.total_ms
        final = ChatFinal(
            log_id=uuid4(),
            conversation_id=None,
            path=outcome.path,
            language=understood_language,
            answer=outcome.answer,
            headline=outcome.headline,
            sources=outcome.sources or [],
            followup=outcome.followup,
            referral=referral_details,
            mascot_state="answering" if outcome.path in ("fact", "rag") else "unsure",
        )
        try:
            async with self.db.transaction() as connection:
                await write_log(connection, entry, final)
                if user is not None:
                    conversation_id = conversation_id or await create_conversation(connection, user.id)
                    await write_messages(
                        connection, conversation_id, request.question, final, entry.referred_office_id
                    )
                    final.conversation_id = conversation_id
        except Exception:
            log.exception("The Query Logger failed")
        return final


def elapsed_ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


async def load_profile(connection, user: User | None) -> Profile:
    if user is None:
        return {}
    row = await (
        await connection.execute(
            "select nationality, residency, major, year, is_commuter from public.profiles where user_id = %s",
            (user.id,),
        )
    ).fetchone()
    return {k: v for k, v in (row or {}).items() if v is not None}


def followup_outcome(field_name: str, language: AnswerLanguage) -> Outcome:
    question = referral.FOLLOWUPS[field_name][language]
    return Outcome(path="followup", answer=question, followup=Followup(question=question, field=field_name))


async def fact_outcome(connection, fact_id: UUID, language: AnswerLanguage) -> Outcome:
    row = await (
        await connection.execute(
            """select f.id, f.headline_en, f.headline_ar, f.answer_en, f.answer_ar, f.source_url, f.last_verified,
                      t.name_en as term_en, t.name_ar as term_ar,
                      coalesce(d.title_en, o.name_en) as title_en, coalesce(d.title_ar, o.name_ar) as title_ar
               from public.facts f
               join public.offices o on o.id = f.office_id
               left join public.terms t on t.code = f.term_code
               left join lateral (
                 select title_en, title_ar from public.documents
                 where source_url = f.source_url and status = 'published' limit 1
               ) d on true
               where f.id = %s""",
            (fact_id,),
        )
    ).fetchone()
    ar = language == "ar"
    source = Source(
        ref=None,
        kind="fact",
        id=row["id"],
        title=row["title_ar"] if ar else row["title_en"],
        url=row["source_url"],
        last_verified=row["last_verified"],
        term=row["term_ar"] if ar else row["term_en"],
    )
    return Outcome(
        path="fact",
        answer=row["answer_ar"] if ar else row["answer_en"],
        headline=row["headline_ar"] if ar else row["headline_en"],
        sources=[source],
    )


def passage_sources(answer: str, passages: list[Passage], language: AnswerLanguage) -> list[Source]:
    ar = language == "ar"
    sources = []
    for number in citation_checker.cited_in_order(answer):
        passage = passages[number - 1]
        sources.append(
            Source(
                ref=f"P{number}",
                kind="passage",
                id=passage.id,
                title=passage.title_ar if ar else passage.title_en,
                url=passage.url,
                last_verified=passage.last_verified,
                term=passage.term_ar if ar else passage.term_en,
            )
        )
    return sources
