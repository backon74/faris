"""Rerun ingestion from the dashboard (POST /admin/ingest).

Fetches each published document again from its source_url, rebuilds its
passages (texts are embedded again only when they change) and sets
last_verified to today. Fact question forms without an embedding are
embedded. Facts themselves are never changed here: staff manage them in
the dashboard. The CSV loader (scripts/ingest.py) is for the first load
from a terminal.

Runs in a worker thread with a synchronous connection, inside one staff
transaction, so audit_log rows name the admin.
"""

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
import psycopg

from app.models.admin import IngestReport
from app.services.embeddings import Embedder
from scripts.collect import SOURCES, USER_AGENT, build
from scripts.ingest import Ingest, read_csv

BAHRAIN = ZoneInfo("Asia/Bahrain")


def fetch(client: httpx.Client, url: str) -> tuple[str, dict]:
    """The text of a document and who it applies to, read in the same way as
    by scripts/collect.py. A document that staff added has no row in
    sources.csv and is read as an ordinary page or PDF."""
    known = {row["url"]: row for row in read_csv(SOURCES)} if SOURCES.exists() else {}
    return build(known.get(url) or {"id": "", "url": url, "doc_type": "page"}, client)


def refresh(
    database_url: str,
    role: str,
    embedder: Embedder,
    actor_id: UUID,
    document_id: UUID | None = None,
    client: httpx.Client | None = None,
) -> IngestReport | None:
    """Returns None when document_id names no published document."""
    today = datetime.now(BAHRAIN).date()
    client = client or httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=60)
    failed: dict[str, str] = {}
    with psycopg.connect(database_url) as connection, client:
        connection.execute(f"set role {role}")
        with connection.transaction():
            connection.execute("select set_config('app.actor_id', %s, true)", (str(actor_id),))
            documents = connection.execute(
                """select id, source_url from public.documents
                   where status = 'published' and (%s::uuid is null or id = %s::uuid)
                   order by source_url""",
                (document_id, document_id),
            ).fetchall()
            if document_id is not None and not documents:
                return None
            ingest = Ingest(connection, embedder)
            done = 0
            for doc_id, url in documents:
                try:
                    body, applies_to = fetch(client, url)
                except (httpx.HTTPError, ValueError) as error:
                    failed[url] = str(error) or type(error).__name__
                    continue
                ingest.passages(str(doc_id), body, applies_to)
                connection.execute(
                    "update public.documents set last_verified = %s where id = %s and last_verified <> %s",
                    (today, doc_id, today),
                )
                done += 1

            forms = connection.execute(
                "select id, text from public.fact_question_forms where embedding is null"
            ).fetchall()
            if forms:
                vectors = ingest.embed([text for _, text in forms])
                with connection.cursor() as cursor:
                    cursor.executemany(
                        "update public.fact_question_forms set embedding = %s::extensions.vector where id = %s",
                        [(vector, form_id) for (form_id, _), vector in zip(forms, vectors, strict=True)],
                    )
    counts = ingest.report.counts
    return IngestReport(
        documents=done,
        passages_written=counts.get("passages written", 0),
        texts_embedded=counts.get("texts embedded", 0),
        failed=failed,
    )
