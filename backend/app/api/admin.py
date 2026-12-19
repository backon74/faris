"""Admin API (design contract, Section 5): content management (FR8), the
review queue (FR9), usage stats (FR17), settings and ingestion. Every write
goes through staff_transaction, so audit_log names the staff member."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import date, timedelta
from typing import Annotated, Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from psycopg import AsyncConnection, sql
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app.models.admin import (
    DayStats,
    Document,
    DocumentCreate,
    DocumentUpdate,
    Fact,
    FactCreate,
    FactUpdate,
    IngestReport,
    Office,
    OfficeCreate,
    OfficeUpdate,
    QuestionForm,
    ReviewItem,
    ReviewStatus,
    ReviewUpdate,
    SettingsUpdate,
    Status,
    Term,
    TermCreate,
    TermUpdate,
)
from app.services.auth import User, require_admin, require_staff
from app.services.embeddings import to_pgvector
from app.services.refresh import refresh

router = APIRouter(prefix="/admin", tags=["admin"])
Staff = Annotated[User, Depends(require_staff)]
Admin = Annotated[User, Depends(require_admin)]
NOT_FOUND = "Not found"


@contextmanager
def database_errors() -> Iterator[None]:
    """Constraint failures become 409 or 422 with a readable detail."""
    try:
        yield
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "An entry with the same key already exists") from None
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(422, "Unknown office or term, or the entry is still in use") from None
    except psycopg.errors.CheckViolation:
        raise HTTPException(
            422, "A value is out of range (for example, a term that ends before it starts)"
        ) from None


@asynccontextmanager
async def staff_write(request: Request, user: User) -> AsyncIterator[AsyncConnection]:
    with database_errors():
        async with request.app.state.db.staff_transaction(user.id) as connection:
            yield connection


async def fetch_all(request: Request, query: str | sql.Composable, params: Any = ()) -> list[dict]:
    async with request.app.state.db.connection() as connection:
        return await (await connection.execute(query, params)).fetchall()


def values(body: BaseModel, exclude: set[str] = frozenset()) -> dict[str, Any]:
    """The fields sent in a PATCH body, JSON wrapped for jsonb columns."""
    sent = body.model_dump(exclude_unset=True, exclude=exclude)
    return {key: Jsonb(value) if isinstance(value, dict) else value for key, value in sent.items()}


async def insert(connection: AsyncConnection, table: str, row: dict[str, Any], key: str = "id") -> Any:
    query = sql.SQL("insert into public.{} ({}) values ({}) returning {}").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, row)),
        sql.SQL(", ").join(sql.Placeholder() * len(row)),
        sql.Identifier(key),
    )
    return (await (await connection.execute(query, list(row.values()))).fetchone())[key]


async def update(connection: AsyncConnection, table: str, key: str, value: Any, row: dict[str, Any]) -> bool:
    if not row:
        found = await connection.execute(
            sql.SQL("select 1 from public.{} where {} = %s").format(
                sql.Identifier(table), sql.Identifier(key)
            ),
            (value,),
        )
        return await found.fetchone() is not None
    query = sql.SQL("update public.{} set {} where {} = %s").format(
        sql.Identifier(table),
        sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(column)) for column in row),
        sql.Identifier(key),
    )
    return (await connection.execute(query, [*row.values(), value])).rowcount == 1


async def delete(connection: AsyncConnection, table: str, key: str, value: Any) -> bool:
    query = sql.SQL("delete from public.{} where {} = %s").format(sql.Identifier(table), sql.Identifier(key))
    return (await connection.execute(query, (value,))).rowcount == 1


# ----------------------------------------------------------------- Facts

FACTS = """
select f.*, coalesce(
         (select json_agg(json_build_object('language', q.language, 'text', q.text) order by q.language, q.text)
          from public.fact_question_forms q where q.fact_id = f.id), '[]') as question_forms
from public.facts f
"""


async def embed(request: Request, texts: list[str]) -> list[list[float]]:
    return await asyncio.to_thread(request.app.state.embedder.embed, texts)


async def write_question_forms(
    request: Request, connection: AsyncConnection, fact_id: UUID, forms: list[QuestionForm]
) -> None:
    """Replaces the question forms; only new texts are embedded."""
    old = await (
        await connection.execute(
            "select language::text, text, embedding::text from public.fact_question_forms where fact_id = %s",
            (fact_id,),
        )
    ).fetchall()
    kept = {(row["language"], row["text"]): row["embedding"] for row in old}
    wanted = list(dict.fromkeys((form.language, form.text.strip()) for form in forms))
    new_texts = [text for language, text in wanted if (language, text) not in kept]
    vectors = (
        dict(zip(new_texts, map(to_pgvector, await embed(request, new_texts)), strict=True))
        if new_texts
        else {}
    )
    await connection.execute("delete from public.fact_question_forms where fact_id = %s", (fact_id,))
    async with connection.cursor() as cursor:
        await cursor.executemany(
            """insert into public.fact_question_forms (fact_id, language, text, embedding)
               values (%s, %s, %s, %s::extensions.vector)""",
            [
                (fact_id, language, text, kept.get((language, text)) or vectors[text])
                for language, text in wanted
            ],
        )


@router.get("/facts")
async def list_facts(
    _: Staff,
    request: Request,
    status: Status | None = None,
    category: str | None = None,
    term_code: str | None = None,
) -> list[Fact]:
    rows = await fetch_all(
        request,
        FACTS
        + """where (%(status)s::public.content_status is null or f.status = %(status)s)
               and (%(category)s::text is null or f.category::text = %(category)s)
               and (%(term)s::text is null or f.term_code = %(term)s)
             order by f.fact_key, f.term_code nulls first""",
        {"status": status, "category": category, "term": term_code},
    )
    return [Fact(**row) for row in rows]


@router.get("/facts/{fact_id}")
async def get_fact(fact_id: UUID, _: Staff, request: Request) -> Fact:
    rows = await fetch_all(request, FACTS + "where f.id = %s", (fact_id,))
    if not rows:
        raise HTTPException(404, NOT_FOUND)
    return Fact(**rows[0])


@router.post("/facts", status_code=201)
async def create_fact(body: FactCreate, user: Staff, request: Request) -> Fact:
    async with staff_write(request, user) as connection:
        fact_id = await insert(
            connection,
            "facts",
            values(body, exclude={"question_forms"}) | {"applies_to": Jsonb(body.applies_to)},
        )
        await write_question_forms(request, connection, fact_id, body.question_forms)
    return await get_fact(fact_id, user, request)


@router.patch("/facts/{fact_id}")
async def update_fact(fact_id: UUID, body: FactUpdate, user: Staff, request: Request) -> Fact:
    async with staff_write(request, user) as connection:
        if not await update(connection, "facts", "id", fact_id, values(body, exclude={"question_forms"})):
            raise HTTPException(404, NOT_FOUND)
        if body.question_forms is not None:
            await write_question_forms(request, connection, fact_id, body.question_forms)
    return await get_fact(fact_id, user, request)


@router.delete("/facts/{fact_id}", status_code=204, response_class=Response)
async def delete_fact(fact_id: UUID, user: Staff, request: Request) -> Response:
    async with staff_write(request, user) as connection:
        if not await delete(connection, "facts", "id", fact_id):
            raise HTTPException(404, NOT_FOUND)
    return Response(status_code=204)


# ------------------------------------------------------------- Documents

DOCUMENTS = """
select d.*, (select count(*) from public.passages p where p.document_id = d.id)::int as passages
from public.documents d
"""


@router.get("/documents")
async def list_documents(_: Staff, request: Request, status: Status | None = None) -> list[Document]:
    rows = await fetch_all(
        request,
        DOCUMENTS
        + "where (%(status)s::public.content_status is null or d.status = %(status)s) order by d.title_en",
        {"status": status},
    )
    return [Document(**row) for row in rows]


@router.get("/documents/{document_id}")
async def get_document(document_id: UUID, _: Staff, request: Request) -> Document:
    rows = await fetch_all(request, DOCUMENTS + "where d.id = %s", (document_id,))
    if not rows:
        raise HTTPException(404, NOT_FOUND)
    return Document(**rows[0])


@router.post("/documents", status_code=201)
async def create_document(body: DocumentCreate, user: Staff, request: Request) -> Document:
    """The document's passages are built by POST /admin/ingest?document_id=..."""
    async with staff_write(request, user) as connection:
        document_id = await insert(connection, "documents", values(body))
    return await get_document(document_id, user, request)


@router.patch("/documents/{document_id}")
async def update_document(document_id: UUID, body: DocumentUpdate, user: Staff, request: Request) -> Document:
    async with staff_write(request, user) as connection:
        if not await update(connection, "documents", "id", document_id, values(body)):
            raise HTTPException(404, NOT_FOUND)
    return await get_document(document_id, user, request)


@router.delete("/documents/{document_id}", status_code=204, response_class=Response)
async def delete_document(document_id: UUID, user: Staff, request: Request) -> Response:
    async with staff_write(request, user) as connection:
        if not await delete(connection, "documents", "id", document_id):
            raise HTTPException(404, NOT_FOUND)
    return Response(status_code=204)


# --------------------------------------------------------------- Offices


@router.get("/offices")
async def list_offices(_: Staff, request: Request) -> list[Office]:
    return [
        Office(**row) for row in await fetch_all(request, "select * from public.offices order by name_en")
    ]


@router.get("/offices/{office_id}")
async def get_office(office_id: UUID, _: Staff, request: Request) -> Office:
    rows = await fetch_all(request, "select * from public.offices where id = %s", (office_id,))
    if not rows:
        raise HTTPException(404, NOT_FOUND)
    return Office(**rows[0])


@router.post("/offices", status_code=201)
async def create_office(body: OfficeCreate, user: Staff, request: Request) -> Office:
    async with staff_write(request, user) as connection:
        office_id = await insert(connection, "offices", values(body))
    return await get_office(office_id, user, request)


@router.patch("/offices/{office_id}")
async def update_office(office_id: UUID, body: OfficeUpdate, user: Staff, request: Request) -> Office:
    async with staff_write(request, user) as connection:
        if not await update(connection, "offices", "id", office_id, values(body)):
            raise HTTPException(404, NOT_FOUND)
    return await get_office(office_id, user, request)


@router.delete("/offices/{office_id}", status_code=204, response_class=Response)
async def delete_office(office_id: UUID, user: Staff, request: Request) -> Response:
    """Refused with 422 while a fact still names the office."""
    async with staff_write(request, user) as connection:
        if not await delete(connection, "offices", "id", office_id):
            raise HTTPException(404, NOT_FOUND)
    return Response(status_code=204)


# ----------------------------------------------------------------- Terms


@router.get("/terms")
async def list_terms(_: Staff, request: Request) -> list[Term]:
    return [Term(**row) for row in await fetch_all(request, "select * from public.terms order by starts_on")]


@router.get("/terms/{code}")
async def get_term(code: str, _: Staff, request: Request) -> Term:
    rows = await fetch_all(request, "select * from public.terms where code = %s", (code,))
    if not rows:
        raise HTTPException(404, NOT_FOUND)
    return Term(**rows[0])


@router.post("/terms", status_code=201)
async def create_term(body: TermCreate, user: Staff, request: Request) -> Term:
    async with staff_write(request, user) as connection:
        code = await insert(connection, "terms", values(body), key="code")
    return await get_term(code, user, request)


@router.patch("/terms/{code}")
async def update_term(code: str, body: TermUpdate, user: Staff, request: Request) -> Term:
    async with staff_write(request, user) as connection:
        if not await update(connection, "terms", "code", code, values(body)):
            raise HTTPException(404, NOT_FOUND)
    return await get_term(code, user, request)


@router.delete("/terms/{code}", status_code=204, response_class=Response)
async def delete_term(code: str, user: Staff, request: Request) -> Response:
    """Refused with 422 while a fact or document still names the term."""
    async with staff_write(request, user) as connection:
        if not await delete(connection, "terms", "code", code):
            raise HTTPException(404, NOT_FOUND)
    return Response(status_code=204)


# ---------------------------------------------------------------- Review

# The same condition as the partial index on query_logs (Section 4).
NEEDS_REVIEW = "(q.path in ('referral', 'followup', 'error') or q.rating = -1 or q.citation_failed)"
REVIEW = f"""
select q.id, q.log_date, q.question_text, q.rewritten_question, q.language, q.answer_text, q.path,
       q.top_score, q.rating, q.citation_failed, o.name_en as referred_office, q.review_status
from public.query_logs q
left join public.offices o on o.id = q.referred_office_id
where {NEEDS_REVIEW}
"""


@router.get("/review")
async def review_queue(
    _: Staff,
    request: Request,
    status: ReviewStatus = "open",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ReviewItem]:
    """Referred, unanswered (follow-up or error), low-rated and
    citation-stopped questions, newest day first (FR9)."""
    rows = await fetch_all(
        request,
        REVIEW + "and q.review_status = %s order by q.log_date desc, q.id limit %s offset %s",
        (status, limit, offset),
    )
    return [ReviewItem(**row) for row in rows]


@router.patch("/review/{log_id}")
async def update_review(log_id: UUID, body: ReviewUpdate, user: Staff, request: Request) -> ReviewItem:
    async with staff_write(request, user) as connection:
        changed = await connection.execute(
            f"update public.query_logs q set review_status = %s where q.id = %s and {NEEDS_REVIEW}",
            (body.review_status, log_id),
        )
        if changed.rowcount != 1:
            raise HTTPException(404, NOT_FOUND)
    rows = await fetch_all(request, REVIEW + "and q.id = %s", (log_id,))
    return ReviewItem(**rows[0])


# ----------------------------------------------------------------- Stats


@router.get("/stats")
async def stats(
    _: Staff,
    request: Request,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
) -> list[DayStats]:
    """Usage by day (FR17). Defaults to the last 30 days. Days without
    questions are left out."""
    to = to or date.today()
    from_ = from_ or to - timedelta(days=29)
    if from_ > to:
        raise HTTPException(422, "from must not be after to")
    rows = await fetch_all(
        request,
        """select log_date as day, count(*)::int as questions,
                  count(*) filter (where path = 'fact')::int as fact,
                  count(*) filter (where path = 'rag')::int as rag,
                  count(*) filter (where path = 'followup')::int as followup,
                  count(*) filter (where path = 'referral')::int as referral,
                  count(*) filter (where path = 'error')::int as error,
                  count(*) filter (where citation_failed)::int as citation_failed,
                  count(*) filter (where rating = 1)::int as helpful,
                  count(*) filter (where rating = -1)::int as not_helpful,
                  (percentile_cont(0.5) within group (order by total_ms))::int as median_total_ms,
                  (percentile_cont(0.5) within group (order by first_token_ms))::int as median_first_token_ms
           from public.query_logs
           where log_date between %s and %s
           group by log_date
           order by log_date""",
        (from_, to),
    )
    return [DayStats(**row) for row in rows]


# -------------------------------------------------------------- Settings


@router.get("/settings")
async def get_settings(_: Admin, request: Request) -> dict[str, Any]:
    rows = await fetch_all(request, "select key, value from public.settings order by key")
    return {row["key"]: row["value"] for row in rows}


@router.put("/settings")
async def put_settings(body: SettingsUpdate, user: Admin, request: Request) -> dict[str, Any]:
    """Only the keys sent change. The pipeline reads them within a minute;
    this server at once."""
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    async with staff_write(request, user) as connection:
        for key, value in changes.items():
            await connection.execute(
                """insert into public.settings (key, value) values (%s, %s)
                   on conflict (key) do update set value = excluded.value
                   where settings.value is distinct from excluded.value""",
                (key, Jsonb(value)),
            )
    request.app.state.db.forget_settings()
    return await get_settings(user, request)


# ---------------------------------------------------------------- Ingest


@router.post("/ingest")
async def ingest(user: Admin, request: Request, document_id: UUID | None = None) -> IngestReport:
    """Fetches every published document (or one) again from its source_url,
    rebuilds its passages and embeds what changed. Facts are not touched."""
    db = request.app.state.db
    report = await asyncio.to_thread(
        refresh, db.url, db.role, request.app.state.embedder, user.id, document_id
    )
    if report is None:
        raise HTTPException(404, NOT_FOUND)
    return report
