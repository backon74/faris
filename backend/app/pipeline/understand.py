"""Question Understanding (design contract, Section 6, step 1).

The small model detects the language, rewrites a follow-up into a full
question from the last turns, gives the question in plain English
(question_en) for full-text search, and pulls out details the student
states, a named term, a declined follow-up and the topic. Nothing here is
stored.
"""

import csv
import logging
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

from app.models.api import HistoryItem
from app.pipeline.types import Language, Profile, ProfileField

log = logging.getLogger(__name__)
# data/glossary.csv in the repository; /srv/data/glossary.csv in the Docker image.
HERE = Path(__file__).resolve()
GLOSSARY_PATHS = (HERE.parents[3] / "data" / "glossary.csv", HERE.parents[2] / "data" / "glossary.csv")
HISTORY_ITEMS = 8  # the last 4 turns, a question and an answer each
ARABIC = re.compile(r"[؀-ۿ]")
LATIN = re.compile(r"[A-Za-z]")

Topic = Literal[
    "university", "about_faris", "greeting", "thanks", "chat", "legal", "visa", "personal", "out_of_scope"
]  # fmt: skip


# The same codes as the profile form (shared/i18n options), so a detail
# stated in the chat and a saved profile match applies_to the same way.
Nationality = Literal["bahraini", "saudi", "emirati", "kuwaiti", "omani", "qatari", "other"]
Major = Literal[
    "computer_science", "computer_engineering", "software_engineering", "cybersecurity", "data_science_ai",
    "civil_engineering", "mechanical_engineering", "industrial_engineering", "finance", "management",
    "digital_marketing", "human_resources", "accounting_technology", "multimedia_design", "other",
]  # fmt: skip


class SessionDetails(BaseModel):
    nationality: Nationality | None = Field(description="Any other nationality is other")
    residency: Literal["resident", "non_resident"] | None = Field(description="Resident of Bahrain or not")
    major: Major | None = Field(description="The student's major; any major not listed is other")
    year: int | None = Field(description="Year of study, 1 to 6")
    is_commuter: bool | None = Field(description="Travels to campus daily from outside Bahrain")


class Understanding(BaseModel):
    language: Language = Field(description="Language of the student's latest message")
    question: str = Field(description="The full, standalone question in the student's own language")
    question_en: str = Field(description="The full question in plain English, AUBH terms in standard form")
    topic: Topic
    programs: list[Major] = Field(
        description="The majors the full question is about, in the order it names them"
    )
    needs_major: bool = Field(
        description="The answer differs by major, and the student did not say which major"
    )
    session_details: SessionDetails
    term_code: str | None = Field(description="Code of the term the question names, from the list, else null")
    declined_field: ProfileField | None = Field(
        description="The profile field Faris last asked about, if the student refused or skipped it"
    )

    def profile(self) -> Profile:
        return self.session_details.model_dump(exclude_none=True)


@lru_cache
def glossary() -> str:
    path = next(p for p in GLOSSARY_PATHS if p.exists())
    with path.open(encoding="utf-8") as file:
        return "\n".join(f"{row['term_ar']} = {row['term_en']}" for row in csv.DictReader(file))


SYSTEM = """You read questions that students send to Faris, the assistant of the American University of Bahrain (AUBH). Students write in English, Arabic (often Gulf dialect) or a mix of both.

For the student's latest message:
- language: "en", "ar" or "mixed" (Arabic and English words together in one message).
- question: the full question in the student's own language. If the message is a follow-up ("and for Spring?", "and for Computer Science?", "what do I need before the AI one?", "tell me more", "yes please") or an answer to Faris's question, rewrite it as one standalone question using the conversation: name the major, the course with its code, the term or the topic it refers to. When Faris's last message offered something and the student accepts, the question is that offer. Otherwise keep it as it is.
- question_en: the same full question in plain English. Turn Gulf dialect and mixed Arabic-English into standard English, using the AUBH terms from the glossary below. Write course codes as "FINC 231". If the question is already English, copy it and only write out short forms ("prereq" is prerequisite, "CS" is Computer Science).
- programs: every major the full question is about, also when it comes from the conversation ("and what about its electives?"). Empty when the question is not about a major's courses, credits, plan, careers or cost. "engineering" or "business" alone is not a major.
- needs_major: true only when the student asks about their own studies, the right answer is different for each major, and neither the question nor the conversation says which one ("What electives can I take?", "How many credits do I need to graduate?"). False for a question about one course, about all majors ("Which majors have an AI course?") or about a rule that is the same for everyone.
- topic: "university" for AUBH itself and anything about studying there (admissions, fees, registration, calendar, courses, advising, campus, services, student life). "about_faris" when the student asks who or what Faris is, what Faris can do or how Faris works ("who are you?", "who is Faris", "what can you help me with?", "منو أنت؟"). "greeting" for a message that is only a greeting ("hi", "السلام عليكم"), "thanks" for a message that only thanks Faris or says goodbye. "chat" for light talk that needs no facts about AUBH: "how are you?", a joke, being nervous, tired or stressed about exams, or general advice on how to study, plan time or prepare for an exam. A greeting or a feeling followed by a question about AUBH takes the topic of the question. "legal" for legal advice, "visa" for visas, residency permits and immigration. "personal" when the student seems to be struggling or unsafe, or asks about their health or another private matter; choose it over "chat" when in doubt. A question about AUBH's counseling, medical services or special circumstances is "university". "out_of_scope" for anything else: homework or essays to be written, general knowledge, news, other universities.
- session_details: profile details the student states about themselves anywhere in the conversation (nationality, residency, major, year, commuting). Null for anything not stated. Never guess.
- term_code: the code of the term the question names ("next semester", "Spring", "this summer", "الفصل الجاي"), chosen from the term list using today's date. Null when no term is named.
- declined_field: when Faris's last message asked for a profile detail and the student refused or skipped it ("I'd rather not say", "just tell me"), that field. Otherwise null.

Glossary (Arabic = English):
{glossary}"""


def heuristic(question: str) -> Understanding:
    """Used when the model cannot be reached: the question as it is."""
    arabic, latin = bool(ARABIC.search(question)), bool(LATIN.search(question))
    language: Language = "mixed" if arabic and latin else "ar" if arabic else "en"
    return Understanding(
        language=language,
        question=question,
        question_en=question,
        topic="university",
        programs=[],
        needs_major=False,
        session_details=SessionDetails(
            nationality=None, residency=None, major=None, year=None, is_commuter=None
        ),
        term_code=None,
        declined_field=None,
    )


def render_history(history: list[HistoryItem]) -> str:
    lines = [
        f"{'Student' if item.sender == 'student' else 'Faris'}: {item.content}"
        for item in history[-HISTORY_ITEMS:]
    ]
    return "\n".join(lines) or "(none)"


class QuestionUnderstanding:
    def __init__(self, client: anthropic.AsyncAnthropic):
        self._client = client

    async def __call__(
        self, question: str, history: list[HistoryItem], terms: list[dict], today: date, model: str
    ) -> Understanding:
        term_list = (
            "\n".join(f"{t['code']}: {t['name_en']} ({t['starts_on']} to {t['ends_on']})" for t in terms)
            or "(none)"
        )
        prompt = (
            f"Today: {today.isoformat()}\n\nTerms:\n{term_list}\n\n"
            f"Conversation so far:\n{render_history(history)}\n\n"
            f"Latest message:\n{question}"
        )
        try:
            response = await self._client.messages.parse(
                model=model,
                max_tokens=2048,
                output_config={"effort": "low"},
                system=SYSTEM.format(glossary=glossary()),
                messages=[{"role": "user", "content": prompt}],
                output_format=Understanding,
            )
        except anthropic.APIError as error:
            log.warning("Question Understanding failed, using the question as it is: %s", error)
            return heuristic(question)
        if response.stop_reason in ("refusal", "max_tokens") or response.parsed_output is None:
            log.warning(
                "Question Understanding stopped (%s), using the question as it is", response.stop_reason
            )
            return heuristic(question)
        result = response.parsed_output
        if result.term_code not in {t["code"] for t in terms}:
            result.term_code = None
        return result
