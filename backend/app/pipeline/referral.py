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
        "en": "Which major are you in? The answer is different for each one.",
        "ar": "ما تخصصك؟ تختلف الإجابة حسب التخصص.",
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

# Why Faris does not answer, by the topic of the question. "unsure" is for
# questions about AUBH without enough evidence. The Arabic is checked by a team
# member, like the follow-up questions.
REASONS: dict[str, dict[AnswerLanguage, str]] = {
    "visa": {
        "en": "Visa and residency rules depend on your own case, so I won’t guess.",
        "ar": "تختلف قواعد التأشيرة والإقامة حسب حالتك، لذلك لن أخمّن.",
    },
    "legal": {
        "en": "I can’t give legal advice, because a wrong answer could cause you problems.",
        "ar": "لا أستطيع تقديم استشارة قانونية، لأن الإجابة الخاطئة قد تسبب لك مشكلة.",
    },
    "personal": {
        "en": "This is better to talk about with a person than with an AI like me.",
        "ar": "من الأفضل أن تتحدث عن هذا مع شخص، لا مع مساعد ذكاء اصطناعي مثلي.",
    },
    "out_of_scope": {
        "en": "I can’t help with that one. I only know about AUBH and studying here.",
        "ar": "لا أستطيع المساعدة في هذا السؤال. أعرف فقط ما يخص الجامعة والدراسة فيها.",
    },
    "unsure": {
        "en": "I couldn’t find a clear answer in AUBH’s documents, and I won’t guess.",
        "ar": "لم أجد إجابة واضحة في وثائق الجامعة، ولن أخمّن.",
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


def referral_sentence(reason: str, office: dict, language: AnswerLanguage) -> str:
    """The answer of the referral path: why Faris does not answer, then who
    can help, in the question's language."""
    why = REASONS.get(reason, REASONS["unsure"])[language]
    if reason == "out_of_scope":
        who = (
            "إن كان سؤالك عن الجامعة، يمكنك التواصل معها هنا."
            if language == "ar"
            else "If your question is about AUBH, you can contact them here."
        )
    elif office["name_en"] == MAIN_CONTACT:
        who = (
            "يمكن للجامعة توجيهك إلى الشخص المناسب."
            if language == "ar"
            else "AUBH can point you to the right person."
        )
    elif language == "ar":
        who = f"يمكنك التواصل مع: **{office['name_ar']}**."
    else:
        who = f"Please contact: **{office['name_en']}**."
    return f"{why}\n\n{who}"


# Who can help when Faris does not search. Any other topic gets the AUBH main contact.
TOPIC_OFFICES = {"personal": "Counseling Center"}


async def topic_office(connection: AsyncConnection, topic: str) -> UUID | None:
    row = await (
        await connection.execute(
            "select id from public.offices where name_en = %s limit 1", (TOPIC_OFFICES.get(topic),)
        )
    ).fetchone()
    return row["id"] if row else None


async def office(connection: AsyncConnection, office_id: UUID | None) -> dict:
    """The office's current row, or the AUBH main contact when there is no
    office or it has no contact details and no location yet."""
    row = None
    if office_id is not None:
        row = await (
            await connection.execute(
                """select * from public.offices
                   where id = %s and coalesce(email, phone, helpdesk_url, location_en) is not null""",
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
