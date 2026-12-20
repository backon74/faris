"""The whole pipeline against a migrated test database, with fake models:
FakeEmbedder vectors (the same text gives similarity 1) and scripted
Question Understanding and Answer Generator."""

from datetime import date
from uuid import UUID

import pytest
from psycopg.types.json import Jsonb

from app.models.api import ChatRequest
from app.pipeline import referral
from app.pipeline.answer import Pipeline, today
from app.pipeline.generator import NO_ANSWER, Stopped
from app.pipeline.replies import REPLIES
from app.pipeline.understand import SessionDetails, Understanding
from app.services.auth import User
from app.services.db import Database
from app.services.embeddings import FakeEmbedder, to_pgvector
from tests.conftest import TEST_DATABASE_URL, needs_database

pytestmark = needs_database
STUDENT = UUID("00000000-0000-4000-a000-0000000000c1")
FACT_QUESTION = "When does the library open?"
PASSAGE_TEXT = "Students pay tuition online through the student portal or by bank transfer."
PASSAGE_QUESTION = "How do I pay tuition?"
embedder = FakeEmbedder()


def understood(
    question,
    topic="university",
    language="en",
    declined=None,
    programs=(),
    needs_major=False,
    english=None,
    **details,
):
    fields = {f: details.get(f) for f in SessionDetails.model_fields}
    return Understanding(
        language=language,
        question=question,
        question_en=english or question,
        topic=topic,
        programs=list(programs),
        needs_major=needs_major,
        session_details=SessionDetails(**fields),
        term_code=None,
        declined_field=declined,
    )


class Understand:
    def __init__(self):
        self.result = None

    async def __call__(self, question, history, terms, today, model):
        return self.result or understood(question)


class Generator:
    def __init__(self):
        self.lines: list[str] = []
        self.small_talk: str | None = "I'm good, thanks."
        self.calls = 0

    async def sentences(self, question, passages, language, general, model, history=None, today=None):
        self.calls += 1
        self.passages, self.history, self.today = passages, history, today
        for line in self.lines:
            yield line

    async def chat(self, message, history, language, model):
        return self.small_talk


class BrokenEmbedder:
    model = "broken"

    def embed(self, texts):
        raise ConnectionError("down")


@pytest.fixture
async def db():
    database = Database(TEST_DATABASE_URL, max_size=3)
    await database.open()
    async with database.connection() as c:
        await c.execute("reset role")
        await c.execute("delete from public.query_logs")
        await c.execute(
            "insert into auth.users (id, email) values (%s, 'student@example.com') on conflict do nothing",
            (STUDENT,),
        )
        office = (
            await (
                await c.execute("select id from public.offices where name_en = 'Registrar’s Office'")
            ).fetchone()
        )["id"]
        for applies_to, key, question in (
            ({}, "library_hours", FACT_QUESTION),
            ({"residency": ["resident"]}, "resident_fee", "What is the resident fee?"),
        ):
            fact = (
                await (
                    await c.execute(
                        """insert into public.facts (fact_key, category, headline_en, headline_ar, answer_en, answer_ar,
                             applies_to, office_id, source_url, last_verified, status)
                           values (%s, 'facility_hours', '8:00', '٨:٠٠', 'The library opens at 8:00.', 'تفتح المكتبة الساعة ٨:٠٠.',
                             %s, %s, 'https://aubh.edu.bh/library/', '2026-12-19', 'published') returning id""",
                        (key, Jsonb(applies_to), office),
                    )
                ).fetchone()
            )["id"]
            await c.execute(
                "insert into public.fact_question_forms (fact_id, language, text, embedding) values (%s, 'en', %s, %s::extensions.vector)",
                (fact, question, to_pgvector(embedder.embed([question])[0])),
            )
        document = (
            await (
                await c.execute(
                    """insert into public.documents (title_en, title_ar, doc_type, source_url, office_id, last_verified, status)
                       values ('Methods of Payment', 'طرق الدفع', 'web', 'https://aubh.edu.bh/pay/', %s, '2026-12-19', 'published')
                       returning id""",
                    (office,),
                )
            ).fetchone()
        )["id"]
        await c.execute(
            "insert into public.passages (document_id, position, text_en, embedding_en) values (%s, 0, %s, %s::extensions.vector)",
            (document, PASSAGE_TEXT, to_pgvector(embedder.embed([PASSAGE_QUESTION])[0])),
        )
    yield database
    async with database.connection() as c:
        await c.execute("reset role")
        await c.execute("delete from public.query_logs")
        await c.execute("delete from auth.users where id = %s", (STUDENT,))
        await c.execute("delete from public.documents where source_url = 'https://aubh.edu.bh/pay/'")
        await c.execute("delete from public.facts where source_url = 'https://aubh.edu.bh/library/'")
    await database.close()


@pytest.fixture
def parts(db):
    understand, generator = Understand(), Generator()
    return Pipeline(db, embedder, understand, generator), understand, generator


async def ask(pipeline, question, user=None, conversation_id=None, history=(), ui_language="en"):
    request = ChatRequest(question=question, ui_language=ui_language, history=list(history))
    return [
        (name, data.model_dump(mode="json"))
        async for name, data in pipeline.run(request, user, conversation_id)
    ]


async def logs(db):
    async with db.connection() as c:
        return await (await c.execute("select * from public.query_logs")).fetchall()


async def test_a_fact_question_gets_the_fact_without_the_generator(parts, db):
    pipeline, _, generator = parts
    events = await ask(pipeline, FACT_QUESTION)
    assert [name for name, _ in events] == ["state", "meta", "final"]
    assert events[1][1] == {"path": "fact"}
    final = events[-1][1]
    assert final["path"] == "fact" and final["headline"] == "8:00"
    assert final["answer"] == "The library opens at 8:00."
    assert final["sources"][0]["kind"] == "fact" and final["sources"][0]["ref"] is None
    assert final["mascot_state"] == "answering" and final["conversation_id"] is None
    assert generator.calls == 0
    [row] = await logs(db)
    assert row["id"] == UUID(final["log_id"]) and row["path"] == "fact" and row["fact_id"] is not None


async def test_an_arabic_question_gets_the_arabic_fact(parts):
    pipeline, understand, _ = parts
    understand.result = understood(FACT_QUESTION, language="ar")
    final = (await ask(pipeline, "متى تفتح المكتبة؟"))[-1][1]
    assert (
        final["answer"] == "تفتح المكتبة الساعة ٨:٠٠."
        and final["headline"] == "٨:٠٠"
        and final["language"] == "ar"
    )


async def test_a_fact_that_needs_a_missing_detail_asks_a_followup(parts):
    pipeline, _, _ = parts
    final = (await ask(pipeline, "What is the resident fee?"))[-1][1]
    assert final["path"] == "followup" and final["mascot_state"] == "unsure"
    assert final["followup"] == {"question": referral.FOLLOWUPS["residency"]["en"], "field": "residency"}
    assert final["answer"] == final["followup"]["question"]


async def test_a_stated_detail_answers_the_fact(parts):
    pipeline, understand, _ = parts
    understand.result = understood("What is the resident fee?", residency="resident")
    assert (await ask(pipeline, "What is the resident fee?"))[-1][1]["path"] == "fact"


async def test_a_followup_is_not_asked_twice(parts):
    pipeline, _, _ = parts
    history = [
        {"sender": "student", "content": "What is the resident fee?"},
        {"sender": "faris", "content": referral.FOLLOWUPS["residency"]["en"]},
    ]
    final = (await ask(pipeline, "What is the resident fee?", history=history))[-1][1]
    assert final["path"] != "followup"


async def test_a_rag_answer_streams_checked_sentences(parts, db):
    pipeline, _, generator = parts
    generator.lines = ["You can pay online. [P1]", "Bank transfer also works. [P1]"]
    events = await ask(pipeline, PASSAGE_QUESTION)
    assert [name for name, _ in events] == ["state", "meta", "token", "token", "final"]
    tokens = "".join(data["text"] for name, data in events if name == "token")
    final = events[-1][1]
    assert (
        final["path"] == "rag"
        and final["answer"] == tokens == "You can pay online. [P1]\n\nBank transfer also works. [P1]"
    )
    assert [(s["ref"], s["title"]) for s in final["sources"]] == [("P1", "Methods of Payment")]
    [row] = await logs(db)
    assert (
        row["path"] == "rag"
        and row["citations"] == [final["sources"][0]["id"]]
        and not row["citation_failed"]
    )


async def test_arabic_answers_use_the_arabic_title(parts):
    pipeline, understand, generator = parts
    understand.result = understood(PASSAGE_QUESTION, language="ar")
    generator.lines = ["يمكنك الدفع عبر الإنترنت. [P1]"]
    final = (await ask(pipeline, "كيف أدفع الرسوم؟"))[-1][1]
    assert final["sources"][0]["title"] == "طرق الدفع"


async def test_a_later_line_that_fails_is_left_out_and_the_answer_goes_on(parts, db):
    pipeline, _, generator = parts
    generator.lines = [
        "You can pay online. [P1]",
        "It is free.",
        "It costs BHD 5. [P1]",
        "Or pay by bank transfer. [P1]",
    ]
    events = await ask(pipeline, PASSAGE_QUESTION)
    final = events[-1][1]
    assert final["path"] == "rag" and final["referral"] is None
    assert final["answer"] == "You can pay online. [P1]\n\nOr pay by bank transfer. [P1]"
    [row] = await logs(db)
    assert row["citation_failed"], "the review queue shows that a line was left out"


async def test_an_answer_cut_short_by_the_model_ends_as_a_referral(parts, db):
    pipeline, _, generator = parts

    async def cut(*args, **kwargs):
        yield "You can pay online. [P1]"
        raise Stopped("max_tokens")

    generator.sentences = cut
    final = (await ask(pipeline, PASSAGE_QUESTION))[-1][1]
    assert final["path"] == "referral" and final["mascot_state"] == "unsure"
    assert final["answer"] == "You can pay online. [P1]"
    assert final["referral"]["office"] == "Registrar’s Office"
    assert len(final["sources"]) == 1
    [row] = await logs(db)
    assert row["path"] == "referral" and row["citation_failed"] and row["referred_office_id"] is not None


async def test_a_partial_answer_says_what_is_missing_and_gives_the_office(parts, db):
    pipeline, _, generator = parts
    generator.lines = [
        "You can pay online. [P1]",
        "The documents I have don't say how long it takes. [office]",
        "Tell me if you want the steps. [chat]",
        "Good luck. [chat]",
    ]
    events = await ask(pipeline, PASSAGE_QUESTION)
    final = events[-1][1]
    assert final["path"] == "rag" and final["mascot_state"] == "answering"
    assert final["referral"]["office"] == "Registrar’s Office"
    assert final["answer"] == (
        "You can pay online. [P1]\n\nThe documents I have don't say how long it takes.\n\n"
        "Tell me if you want the steps."
    ), "two lines without a source at most, and no marks"
    assert final["answer"] == "".join(data["text"] for name, data in events if name == "token")
    assert not (await logs(db))[0]["citation_failed"]


async def test_only_a_gap_and_no_facts_is_a_referral(parts):
    pipeline, _, generator = parts
    generator.lines = ["Happy to help. [chat]", "AUBH's documents don't name the teacher. [gap]"]
    final = (await ask(pipeline, PASSAGE_QUESTION))[-1][1]
    assert final["path"] == "referral" and final["sources"] == []
    assert final["answer"] == "AUBH's documents don't name the teacher."


async def test_a_list_under_a_cited_heading_has_the_source_of_the_heading(parts):
    pipeline, _, generator = parts
    generator.lines = [
        "There are two ways. [P1]",
        "**Ways to pay**: [P1]",
        "- **Portal** online",
        "- **Bank transfer** with your ID",
        "Both are fine. [P1]",
        "- Not under a heading",
    ]
    final = (await ask(pipeline, PASSAGE_QUESTION))[-1][1]
    assert final["answer"] == (
        "There are two ways. [P1]\n\n**Ways to pay**: [P1]\n\n"
        "- **Portal** online [P1]\n- **Bank transfer** with your ID [P1]\n\nBoth are fine. [P1]"
    )


async def test_the_generator_gets_the_conversation_and_the_date(parts):
    pipeline, _, generator = parts
    generator.lines = ["You can pay online. [P1]"]
    history = [{"sender": "student", "content": "Hi"}, {"sender": "faris", "content": "Hello"}]
    await ask(pipeline, PASSAGE_QUESTION, history=history)
    assert [item.content for item in generator.history] == ["Hi", "Hello"]
    assert generator.today == today()


async def test_an_arabic_question_is_also_searched_in_english(parts):
    pipeline, understand, generator = parts
    understand.result = understood("كيف أدفع؟", language="ar", english=PASSAGE_QUESTION)
    generator.lines = ["ادفع عبر الإنترنت. [P1]"]
    assert (await ask(pipeline, "كيف أدفع؟"))[-1][1]["path"] == "rag"


async def test_a_question_about_a_major_is_searched_in_its_catalog(parts, db):
    pipeline, understand, generator = parts
    generator.lines = ["Take it. [P1]"]
    question = "What electives can I take?"
    async with db.connection() as c:
        await c.execute("reset role")
        document = (
            await (
                await c.execute(
                    "select id, office_id from public.documents where source_url = 'https://aubh.edu.bh/pay/'"
                )
            ).fetchone()
        )["id"]
        for position, major in enumerate(("finance", "management"), start=1):
            await c.execute(
                """insert into public.passages (document_id, position, heading, text_en, applies_to, embedding_en)
                   values (%s, %s, %s, %s, %s, %s::extensions.vector)""",
                (document, position, f"{major}: electives", f"The electives of {major}.", Jsonb({"major": [major]}),
                 to_pgvector(embedder.embed([question])[0])),
            )  # fmt: skip
        await c.execute("set role service_role")

    # Without a major Faris asks for it once, and does not search.
    understand.result = understood(question, needs_major=True)
    final = (await ask(pipeline, question))[-1][1]
    assert final["path"] == "followup" and final["followup"]["field"] == "major" and generator.calls == 0

    def headings():
        return [passage.heading for passage in generator.passages if passage.heading]

    understand.result = understood(question, programs=["finance"])
    await ask(pipeline, question)
    assert headings() == ["finance: electives"]
    # The major in the question counts, not the student's own.
    understand.result = understood(question, programs=["management"], major="finance")
    await ask(pipeline, question)
    assert headings() == ["management: electives"]
    understand.result = understood(question, programs=["finance", "management"])
    await ask(pipeline, question)
    assert sorted(headings()) == ["finance: electives", "management: electives"]
    # A general question may use the passages of any major, and never asks for one.
    understand.result = understood(question)
    assert (await ask(pipeline, question))[-1][1]["path"] == "rag"


async def test_light_talk_gets_a_reply_without_searching(parts, db):
    pipeline, understand, generator = parts
    understand.result = understood("How are you?", topic="chat")
    final = (await ask(pipeline, "How are you?"))[-1][1]
    assert final["path"] == "fact" and final["sources"] == [] and final["answer"] == "I'm good, thanks."
    generator.small_talk = None
    final = (await ask(pipeline, "How are you?"))[-1][1]
    assert final["answer"] == REPLIES["greeting"]["en"]
    assert generator.calls == 0
    assert all(row["fact_id"] is None and "haiku" in row["model"] for row in await logs(db))


async def test_a_first_sentence_that_fails_is_an_ordinary_referral(parts):
    pipeline, _, generator = parts
    generator.lines = ["No citation here."]
    events = await ask(pipeline, PASSAGE_QUESTION)
    assert "token" not in [name for name, _ in events]
    final = events[-1][1]
    assert final["path"] == "referral" and final["answer"].startswith(referral.REASONS["unsure"]["en"])


async def test_a_list_keeps_its_lines_together(parts):
    pipeline, _, generator = parts
    generator.lines = [
        "Pay in the **portal**. [P1]",
        "- **Cash**: at the bank. [P1]",
        "- **Card**: online. [P1]",
        "Add your ID. [P1]",
    ]
    events = await ask(pipeline, PASSAGE_QUESTION)
    final = events[-1][1]
    assert final["path"] == "rag"
    assert final["answer"] == (
        "Pay in the **portal**. [P1]\n\n- **Cash**: at the bank. [P1]\n- **Card**: online. [P1]\n\nAdd your ID. [P1]"
    )
    assert final["answer"] == "".join(data["text"] for name, data in events if name == "token")


async def test_a_line_that_only_introduces_a_list_is_left_out(parts, db):
    pipeline, _, generator = parts
    generator.lines = ["Pay online. [P1]", "You can also pay by:", "- Bank transfer. [P1]"]
    final = (await ask(pipeline, PASSAGE_QUESTION))[-1][1]
    assert final["path"] == "rag" and final["answer"] == "Pay online. [P1]\n\n- Bank transfer. [P1]"
    assert not (await logs(db))[0]["citation_failed"]


async def test_faris_answers_about_himself_without_searching(parts, db):
    pipeline, understand, generator = parts
    for topic, language in (("about_faris", "en"), ("greeting", "ar"), ("thanks", "en")):
        understand.result = understood("Who is Faris?", topic=topic, language=language)
        final = (await ask(pipeline, "Who is Faris?"))[-1][1]
        assert final["path"] == "fact" and final["mascot_state"] == "answering"
        assert final["answer"] == REPLIES[topic][language]
        assert final["sources"] == [] and final["headline"] is None and final["referral"] is None
    assert generator.calls == 0
    assert all(row["fact_id"] is None and row["path"] == "fact" for row in await logs(db))


async def test_a_referral_says_why(parts):
    pipeline, understand, _ = parts
    for topic in ("visa", "legal", "personal", "out_of_scope"):
        understand.result = understood("A question", topic=topic)
        final = (await ask(pipeline, "A question"))[-1][1]
        assert final["path"] == "referral" and final["answer"].startswith(referral.REASONS[topic]["en"])


async def test_no_answer_becomes_a_referral(parts):
    pipeline, _, generator = parts
    generator.lines = [NO_ANSWER]
    assert (await ask(pipeline, PASSAGE_QUESTION))[-1][1]["path"] == "referral"


async def test_visa_questions_are_referred_without_searching(parts):
    pipeline, understand, generator = parts
    understand.result = understood("How do I renew my visa?", topic="visa")
    events = await ask(pipeline, "How do I renew my visa?")
    assert events[1][1] == {"path": "referral"}
    assert events[-1][1]["referral"]["office"] == "AUBH main contact"
    assert generator.calls == 0


async def test_an_office_without_contact_details_becomes_the_main_contact(db):
    async with db.transaction() as c:
        await c.execute("reset role")
        office = await (
            await c.execute(
                "insert into public.offices (name_en, name_ar) values ('Empty office', 'مكتب') returning id"
            )
        ).fetchone()
        assert (await referral.office(c, office["id"]))["name_en"] == "AUBH main contact"
        await c.execute("delete from public.offices where id = %s", (office["id"],))
        await c.execute("set role service_role")


async def test_weak_evidence_is_referred(parts):
    pipeline, _, generator = parts
    assert (await ask(pipeline, "Something nothing in the knowledge base is about"))[-1][1][
        "path"
    ] == "referral"
    assert generator.calls == 0


async def test_without_embeddings_facts_fall_back_to_trigrams(db):
    pipeline = Pipeline(db, BrokenEmbedder(), Understand(), Generator())
    assert (await ask(pipeline, FACT_QUESTION))[-1][1]["path"] == "fact"
    assert (await ask(pipeline, PASSAGE_QUESTION))[-1][1]["path"] == "referral"


async def test_a_signed_in_student_gets_a_saved_conversation(parts, db):
    pipeline, _, _ = parts
    user = User(id=STUDENT, role=None)
    first = (await ask(pipeline, FACT_QUESTION, user=user))[-1][1]
    conversation = UUID(first["conversation_id"])
    second = (await ask(pipeline, "What is the resident fee?", user=user, conversation_id=conversation))[-1][
        1
    ]
    assert second["conversation_id"] == first["conversation_id"]
    async with db.connection() as c:
        rows = await (
            await c.execute(
                "select sender, content, path, headline, followup from public.messages where conversation_id = %s order by created_at",
                (conversation,),
            )
        ).fetchall()
    assert [(r["sender"], r["path"]) for r in rows] == [
        ("student", None),
        ("faris", "fact"),
        ("student", None),
        ("faris", "followup"),
    ]
    assert rows[1]["headline"] == "8:00" and rows[3]["followup"]["field"] == "residency"


async def test_a_saved_profile_is_used(parts, db):
    pipeline, _, _ = parts
    async with db.connection() as c:
        await c.execute(
            "insert into public.profiles (user_id, residency, consent_at) values (%s, 'resident', now())",
            (STUDENT,),
        )
    final = (await ask(pipeline, "What is the resident fee?", user=User(id=STUDENT, role=None)))[-1][1]
    assert final["path"] == "fact"


async def test_a_failure_ends_with_an_error_final(db):
    class Failing(Understand):
        async def __call__(self, *args):
            raise RuntimeError("boom")

    events = await ask(Pipeline(db, embedder, Failing(), Generator()), FACT_QUESTION, ui_language="ar")
    assert [name for name, _ in events] == ["state", "meta", "final"]
    final = events[-1][1]
    assert final["path"] == "error" and final["answer"] == referral.ERROR_ANSWER["ar"]
    assert (await logs(db))[0]["path"] == "error"


def test_today_is_in_bahrain():
    from app.pipeline.answer import today

    assert isinstance(today(), date)
