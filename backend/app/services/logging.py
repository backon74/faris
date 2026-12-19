"""Query Logger (design contract, Section 6, step 8, and NFR5).

query_logs holds no user id and only the date. Question text is scrubbed
of email addresses, phone numbers and ID numbers before it is stored.
Signed-in students also get messages rows in their conversation.
"""

import re
from dataclasses import dataclass, field
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from app.models.api import ChatFinal

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"\+?\d{3}[\s-]?\d{4}[\s-]?\d{4}|\b\d{4}[\s-]\d{4}\b|\b\d{8}\b")
ID_NUMBER = re.compile(r"\b\d{9}\b")  # Bahrain CPR
REMOVED = "[removed]"


def scrub(text: str | None) -> str | None:
    if text is None:
        return None
    for pattern in (EMAIL, ID_NUMBER, PHONE):
        text = pattern.sub(REMOVED, text)
    return text


@dataclass
class LogEntry:
    question: str
    rewritten_question: str | None = None
    language: str | None = None
    fact_id: UUID | None = None
    top_score: float | None = None
    citation_failed: bool = False
    referred_office_id: UUID | None = None
    first_token_ms: int | None = None
    total_ms: int | None = None
    models: list[str] = field(default_factory=list)


async def write_log(connection: AsyncConnection, entry: LogEntry, final: ChatFinal) -> UUID:
    citations = [str(s.id) for s in final.sources if s.kind == "passage"]
    row = await (
        await connection.execute(
            """insert into public.query_logs
                 (id, question_text, rewritten_question, language, answer_text, path, fact_id, top_score,
                  citations, citation_failed, referred_office_id, first_token_ms, total_ms, model)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               returning id""",
            (
                final.log_id,
                scrub(entry.question),
                scrub(entry.rewritten_question),
                entry.language,
                final.answer,
                final.path,
                entry.fact_id,
                entry.top_score,
                Jsonb(citations),
                entry.citation_failed,
                entry.referred_office_id,
                entry.first_token_ms,
                entry.total_ms,
                ", ".join(entry.models) or None,
            ),
        )
    ).fetchone()
    return row["id"]


async def create_conversation(connection: AsyncConnection, user_id: UUID) -> UUID:
    row = await (
        await connection.execute(
            "insert into public.conversations (user_id) values (%s) returning id", (user_id,)
        )
    ).fetchone()
    return row["id"]


async def write_messages(
    connection: AsyncConnection,
    conversation_id: UUID,
    question: str,
    final: ChatFinal,
    office_id: UUID | None,
) -> None:
    await connection.execute(
        "insert into public.messages (conversation_id, sender, content, created_at)"
        " values (%s, 'student', %s, clock_timestamp())",
        (conversation_id, question),
    )
    await connection.execute(
        """insert into public.messages
             (conversation_id, sender, content, path, headline, sources, followup, referral_office_id, created_at)
           values (%s, 'faris', %s, %s, %s, %s, %s, %s, clock_timestamp())""",
        (
            conversation_id,
            final.answer,
            final.path,
            final.headline,
            Jsonb([s.model_dump(mode="json") for s in final.sources]),
            Jsonb(final.followup.model_dump(mode="json")) if final.followup else None,
            office_id,
        ),
    )
