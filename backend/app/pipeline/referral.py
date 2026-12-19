"""Referral Service (design contract, Section 6) and the follow-up questions."""

from uuid import UUID

from psycopg import AsyncConnection

from app.models.api import Referral
from app.pipeline.types import AnswerLanguage, ProfileField

MAIN_CONTACT = "AUBH main contact"

# One question per profile field. The Arabic is checked by a team member
# (data/glossary.csv), like the facts.
FOLLOWUPS: dict[ProfileField, dict[AnswerLanguage, str]] = {
    "nationality": {
        "en": "What is your nationality? The answer depends on it.",
        "ar": "ما جنسيتك؟ تختلف الإجابة حسب الجنسية.",
    },
    "residency": {
        "en": "Do you live in Bahrain? The answer depends on it.",
        "ar": "هل تقيم في البحرين؟ تختلف الإجابة حسب ذلك.",
    },
    "major": {
        "en": "What is your major?",
        "ar": "ما تخصصك؟",
    },
    "year": {
        "en": "Which year of your studies are you in?",
        "ar": "في أي سنة دراسية أنت؟",
    },
    "is_commuter": {
        "en": "Do you travel to campus from outside Bahrain?",
        "ar": "هل تأتي إلى الجامعة من خارج البحرين؟",
    },
}

ERROR_ANSWER: dict[AnswerLanguage, str] = {
    "en": "Sorry, something went wrong while answering. Please try again.",
    "ar": "عذرًا، حدث خطأ أثناء الإجابة. يرجى المحاولة مرة أخرى.",
}


def asked_fields(faris_messages: list[str]) -> set[ProfileField]:
    """Fields Faris already asked about in this conversation."""
    asked = set(faris_messages)
    return {field for field, texts in FOLLOWUPS.items() if asked & set(texts.values())}


def referral_sentence(office_en: str, office_ar: str, language: AnswerLanguage) -> str:
    """The one-sentence answer of the referral path, in the question's language."""
    if language == "ar":
        return f"لهذا السؤال، يرجى التواصل مع: {office_ar}."
    return f"For this question, please contact: {office_en}."


async def office(connection: AsyncConnection, office_id: UUID | None) -> dict:
    """The office's current row, or the AUBH main contact when there is no
    office or it has no email, phone or helpdesk form yet."""
    row = None
    if office_id is not None:
        row = await (
            await connection.execute(
                """select * from public.offices
                   where id = %s and coalesce(email, phone, helpdesk_url) is not null""",
                (office_id,),
            )
        ).fetchone()
    if row is None:
        row = await (
            await connection.execute(
                "select * from public.offices where name_en = %s limit 1", (MAIN_CONTACT,)
            )
        ).fetchone()
    if row is None:
        row = await (
            await connection.execute("select * from public.offices order by name_en limit 1")
        ).fetchone()
    return row


def to_referral(row: dict, language: AnswerLanguage) -> Referral:
    return Referral(
        office=row["name_ar"] if language == "ar" else row["name_en"],
        email=row["email"],
        phone=row["phone"],
        location=row["location_ar"] if language == "ar" else row["location_en"],
        helpdesk_url=row["helpdesk_url"],
    )
