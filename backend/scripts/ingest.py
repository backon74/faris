"""Ingestion Script (design contract, Section 3): loads data/ into the
Knowledge Base.

    python -m scripts.ingest                  # facts, offices, terms and documents
    python -m scripts.ingest --skip-documents  # only the CSV files in data/facts
    python -m scripts.ingest --skip-facts      # only the documents; facts are not touched

Reads DATABASE_URL and DEEPINFRA_API_KEY (or the two CLOUDFLARE_ values) from the environment or backend/.env.
Safe to run again: rows are updated in place, and texts are embedded again
only when they change. Run from a terminal, it writes with no acting user,
so audit_log rows have actor_id null (Section 4).

- Terms are matched by code, offices by name_en, facts by fact_key and
  term_code, documents by source_url.
- A fact is published only when its checked_by column names the team member
  who checked its Arabic; otherwise it is loaded as a draft. A fact that is no
  longer in facts.csv is archived.
- What staff wrote in the dashboard is kept: a fact or office that was added
  or changed there is neither archived nor overwritten (updated_by is set).
- Question forms are listed once per fact_key and used for that fact in
  every term.
- Passages are English only (Section 4).
"""

import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

from app.services.embeddings import (
    DeepInfraEmbedder,
    Embedder,
    FakeEmbedder,
    hosted_embedder,
    to_pgvector,
)
from scripts import courses
from scripts.chunking import Chunk, chunk_markdown

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
# The headings of these documents already name the program or the course.
NAMED = {"catalog", "courses", "program"}


@dataclass
class Report:
    counts: dict[str, int] = field(default_factory=dict)

    def add(self, key: str, amount: int = 1) -> None:
        self.counts[key] = self.counts.get(key, 0) + amount

    def __str__(self) -> str:
        return ", ".join(f"{key} {value}" for key, value in sorted(self.counts.items())) or "nothing to do"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as file:
        return [{key: (value or "").strip() for key, value in row.items()} for row in csv.DictReader(file)]


def null(value: str) -> str | None:
    return value or None


def read_page(path: Path) -> tuple[dict[str, str], str]:
    """Front matter (url, fetched) and body of a page saved by collect.py."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.name} has no front matter")
    header, body = text[4:].split("\n---\n", 1)
    meta = dict(line.split(": ", 1) for line in header.splitlines() if ": " in line)
    return meta, body


class Ingest:
    def __init__(self, connection: psycopg.Connection, embedder: Embedder, data: Path = DATA):
        self.db = connection
        self.embedder = embedder
        self.data = data
        self.report = Report()
        self._embeddings: dict[str, str] = {}

    def embed(self, texts: list[str]) -> list[str]:
        missing = [text for text in dict.fromkeys(texts) if text not in self._embeddings]
        if missing:
            for text, vector in zip(missing, self.embedder.embed(missing), strict=True):
                self._embeddings[text] = to_pgvector(vector)
            self.report.add("texts embedded", len(missing))
        return [self._embeddings[text] for text in texts]

    # ------------------------------------------------------------ Terms

    def terms(self) -> None:
        for row in read_csv(self.data / "facts" / "terms.csv"):
            self.db.execute(
                """insert into public.terms (code, name_en, name_ar, starts_on, ends_on)
                   values (%(code)s, %(name_en)s, %(name_ar)s, %(starts_on)s, %(ends_on)s)
                   on conflict (code) do update set
                     name_en = excluded.name_en, name_ar = excluded.name_ar,
                     starts_on = excluded.starts_on, ends_on = excluded.ends_on
                   where (terms.name_en, terms.name_ar, terms.starts_on, terms.ends_on)
                     is distinct from (excluded.name_en, excluded.name_ar, excluded.starts_on, excluded.ends_on)""",
                row,
            )
            self.report.add("terms")

    # ---------------------------------------------------------- Offices

    OFFICE_COLUMNS = (
        "name_ar",
        "email",
        "phone",
        "location_en",
        "location_ar",
        "hours_en",
        "hours_ar",
        "helpdesk_url",
    )

    def offices(self) -> dict[str, str]:
        ids: dict[str, str] = {}
        for row in read_csv(self.data / "facts" / "offices.csv"):
            values = {column: null(row[column]) for column in self.OFFICE_COLUMNS}
            found = self.db.execute(
                "select id, updated_by is not null from public.offices where name_en = %s", (row["name_en"],)
            ).fetchone()
            if found and found[1]:
                ids[row["name_en"]] = str(found[0])
                self.report.add("offices kept as in the dashboard")
                continue
            if found:
                changes = ", ".join(f"{column} = %({column})s" for column in self.OFFICE_COLUMNS)
                unchanged = " and ".join(
                    f"{column} is not distinct from %({column})s" for column in self.OFFICE_COLUMNS
                )
                self.db.execute(
                    f"update public.offices set {changes} where id = %(id)s and not ({unchanged})",
                    {**values, "id": found[0]},
                )
                ids[row["name_en"]] = str(found[0])
            else:
                columns = ", ".join(("name_en", *self.OFFICE_COLUMNS))
                placeholders = ", ".join(f"%({column})s" for column in ("name_en", *self.OFFICE_COLUMNS))
                inserted = self.db.execute(
                    f"insert into public.offices ({columns}) values ({placeholders}) returning id",
                    {**values, "name_en": row["name_en"]},
                ).fetchone()
                ids[row["name_en"]] = str(inserted[0])
            self.report.add("offices")
        return ids

    # ------------------------------------------------------------ Facts

    FACT_COLUMNS = (
        "category",
        "headline_en",
        "headline_ar",
        "answer_en",
        "answer_ar",
        "event_date",
        "applies_to",
        "office_id",
        "source_url",
        "last_verified",
        "status",
    )

    def facts(self, office_ids: dict[str, str]) -> None:
        forms: dict[str, list[tuple[str, str]]] = {}
        for row in read_csv(self.data / "facts" / "question_forms.csv"):
            forms.setdefault(row["fact_key"], []).append((row["language"], row["text"]))

        kept: list[str] = []
        for row in read_csv(self.data / "facts" / "facts.csv"):
            if row["office"] not in office_ids:
                raise ValueError(f"fact {row['fact_key']}: unknown office {row['office']!r}")
            if row["fact_key"] not in forms:
                raise ValueError(f"fact {row['fact_key']}: no question forms in question_forms.csv")
            json.loads(row["applies_to"] or "{}")
            values = {
                "fact_key": row["fact_key"],
                "term_code": null(row["term_code"]),
                "category": row["category"],
                "headline_en": null(row["headline_en"]),
                "headline_ar": null(row["headline_ar"]),
                "answer_en": row["answer_en"],
                "answer_ar": row["answer_ar"],
                "event_date": null(row["event_date"]),
                "applies_to": row["applies_to"] or "{}",
                "office_id": office_ids[row["office"]],
                "source_url": row["source_url"],
                "last_verified": row["last_verified"],
                "status": "published" if row["checked_by"] else "draft",
            }
            found = self.db.execute(
                """select id, updated_by is not null from public.facts
                   where fact_key = %(fact_key)s and term_code is not distinct from %(term_code)s
                   order by (status = 'published') desc, updated_at desc limit 1""",
                values,
            ).fetchone()
            if found and found[1]:
                kept.append(str(found[0]))
                self.report.add("facts kept as in the dashboard")
                continue
            if found:
                fact_id = str(found[0])
                changes = ", ".join(f"{column} = %({column})s" for column in self.FACT_COLUMNS)
                unchanged = " and ".join(
                    f"{column} is not distinct from %({column})s" for column in self.FACT_COLUMNS
                )
                self.db.execute(
                    f"""update public.facts set {changes} where id = %(id)s and not ({unchanged})""",
                    {**values, "id": fact_id},
                )
            else:
                columns = ", ".join(("fact_key", "term_code", *self.FACT_COLUMNS))
                placeholders = ", ".join(
                    f"%({column})s" for column in ("fact_key", "term_code", *self.FACT_COLUMNS)
                )
                fact_id = str(
                    self.db.execute(
                        f"insert into public.facts ({columns}) values ({placeholders}) returning id", values
                    ).fetchone()[0]
                )
            self.report.add(f"facts {values['status']}")
            kept.append(fact_id)
            self.question_forms(fact_id, forms[row["fact_key"]])

        archived = self.db.execute(
            """update public.facts set status = 'archived'
               where status <> 'archived' and updated_by is null and not (id = any(%s::uuid[]))""",
            (kept,),
        ).rowcount
        if archived:
            self.report.add("facts archived", archived)

    def question_forms(self, fact_id: str, forms: list[tuple[str, str]]) -> None:
        existing = self.db.execute(
            "select language::text, text, embedding is not null from public.fact_question_forms where fact_id = %s",
            (fact_id,),
        ).fetchall()
        if sorted((language, text) for language, text, embedded in existing if embedded) == sorted(
            forms
        ) and all(embedded for *_, embedded in existing):
            return
        self.db.execute("delete from public.fact_question_forms where fact_id = %s", (fact_id,))
        vectors = self.embed([text for _, text in forms])
        with self.db.cursor() as cursor:
            cursor.executemany(
                """insert into public.fact_question_forms (fact_id, language, text, embedding)
                   values (%s, %s, %s, %s::extensions.vector)""",
                [
                    (fact_id, language, text, vector)
                    for (language, text), vector in zip(forms, vectors, strict=True)
                ],
            )
        self.report.add("question forms written", len(forms))

    # -------------------------------------------------------- Documents

    def documents(self, office_ids: dict[str, str]) -> None:
        pages = self.data / "sources" / "pages"
        for source in read_csv(self.data / "sources" / "sources.csv"):
            path = pages / f"{source['id']}.md"
            if not path.exists():
                print(
                    f"skipped {source['id']}: no saved page (run python -m scripts.collect)", file=sys.stderr
                )
                self.report.add("documents skipped")
                continue
            meta, body = read_page(path)
            if meta.get("url") != source["url"]:
                raise ValueError(f"{path.name} was saved from {meta.get('url')}, not {source['url']}")
            if source["office"] and source["office"] not in office_ids:
                raise ValueError(f"source {source['id']}: unknown office {source['office']!r}")
            values = {
                "title_en": source["title_en"],
                "title_ar": source["title_ar"],
                "doc_type": source["doc_type"],
                "source_url": source["url"],
                "office_id": office_ids.get(source["office"]) if source["office"] else None,
                "term_code": null(source["term_code"]),
                "last_verified": meta["fetched"],
            }
            found = self.db.execute(
                "select id from public.documents where source_url = %s order by created_at limit 1",
                (source["url"],),
            ).fetchone()
            if found:
                document_id = str(found[0])
                self.db.execute(
                    """update public.documents set title_en = %(title_en)s, title_ar = %(title_ar)s,
                         doc_type = %(doc_type)s, office_id = %(office_id)s, term_code = %(term_code)s,
                         last_verified = %(last_verified)s, status = 'published'
                       where id = %(id)s and (title_en, title_ar, doc_type, office_id, term_code, last_verified, status)
                         is distinct from (%(title_en)s, %(title_ar)s, %(doc_type)s, %(office_id)s::uuid,
                                           %(term_code)s, %(last_verified)s::date, 'published'::public.content_status)""",
                    {**values, "id": document_id},
                )
            else:
                document_id = str(
                    self.db.execute(
                        """insert into public.documents
                             (title_en, title_ar, doc_type, source_url, office_id, term_code, last_verified, status)
                           values (%(title_en)s, %(title_ar)s, %(doc_type)s, %(source_url)s, %(office_id)s,
                                   %(term_code)s, %(last_verified)s, 'published')
                           returning id""",
                        values,
                    ).fetchone()[0]
                )
            self.report.add("documents")
            self.passages(document_id, body, json.loads(meta.get("applies_to") or "{}"))

    def passages(self, document_id: str, body: str, applies_to: dict | None = None) -> None:
        applies_to = applies_to or {}
        title, doc_type = self.db.execute(
            "select title_en, doc_type from public.documents where id = %s", (document_id,)
        ).fetchone()
        chunks = chunk_markdown(body)
        if doc_type not in NAMED:
            chunks = [Chunk(in_document(title, chunk.heading), chunk.text) for chunk in chunks]
        existing = self.db.execute(
            """select position, heading, text_en, applies_to, embedding_en is not null
               from public.passages where document_id = %s order by position""",
            (document_id,),
        ).fetchall()
        wanted = [
            (position, chunk.heading, chunk.text, applies_to)
            for position, chunk in enumerate(chunks, start=1)
        ]
        for major, heading, text in courses.fee_passages(body):
            chunks.append(Chunk(in_document(title, heading), text))
            wanted.append((len(chunks), chunks[-1].heading, text, {"major": [major]}))
        if [tuple(row[:4]) for row in existing] == wanted and all(row[4] for row in existing):
            return
        self.db.execute("delete from public.passages where document_id = %s", (document_id,))
        vectors = self.embed(
            [f"{chunk.heading}\n\n{chunk.text}" if chunk.heading else chunk.text for chunk in chunks]
        )
        with self.db.cursor() as cursor:
            cursor.executemany(
                """insert into public.passages (document_id, position, heading, text_en, applies_to, embedding_en)
                   values (%s, %s, %s, %s, %s, %s::extensions.vector)""",
                [
                    (document_id, p, h, t, Jsonb(a), vector)
                    for (p, h, t, a), vector in zip(wanted, vectors, strict=True)
                ],
            )
        self.report.add("passages written", len(chunks))

    # -------------------------------------------------------------- Run

    def run(self, documents: bool = True, facts: bool = True) -> Report:
        with self.db.transaction():
            self.terms()
            office_ids = self.offices()
            if facts:
                self.facts(office_ids)
            if documents:
                self.documents(office_ids)
        return self.report


def in_document(title: str, heading: str | None) -> str:
    """A heading such as "How to apply" says little without its document."""
    if not heading or heading.lower() == title.lower():
        return title
    return heading if heading.lower().startswith(title.lower()) else f"{title}: {heading}"


def tuned_settings(connection: psycopg.Connection) -> None:
    for row in read_csv(DATA / "settings.csv"):
        old = connection.execute("select value from public.settings where key = %s", (row["key"],)).fetchone()
        value = json.loads(row["value"])
        if old and old[0] != value:
            connection.execute(
                "update public.settings set value = %s where key = %s", (Jsonb(value), row["key"])
            )
            print(f"{row['key']}: {old[0]} is now {value}")


def is_local(database_url: str) -> bool:
    host = urlparse(database_url).hostname
    return host in (None, "", "localhost", "127.0.0.1", "::1") or (host or "").startswith("/")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-documents", action="store_true", help="load only the CSV files in data/facts")
    parser.add_argument(
        "--skip-facts", action="store_true", help="load only the documents, terms and offices"
    )
    parser.add_argument(
        "--tuned-settings",
        action="store_true",
        help="also write the tuned values of data/settings.csv in the settings table",
    )
    parser.add_argument(
        "--fake-embeddings",
        action="store_true",
        help="deterministic vectors instead of the real model; for tests on a local database only",
    )
    parser.add_argument(
        "--embed-again",
        action="store_true",
        help="embed every text again, after changing between DeepInfra and Cloudflare",
    )
    args = parser.parse_args(argv)

    load_dotenv(REPO / "backend" / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        parser.error("DATABASE_URL is not set (backend/.env or the environment)")
    if args.fake_embeddings:
        if not is_local(database_url):
            parser.error("--fake-embeddings only works with a local database")
        embedder: Embedder = FakeEmbedder()
    else:
        keys = [
            os.environ.get(name) or ""
            for name in ("DEEPINFRA_API_KEY", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")
        ]
        if not keys[0] and not all(keys[1:]):
            parser.error(
                "Set DEEPINFRA_API_KEY, or CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN, in backend/.env"
            )
        embedder = hosted_embedder(*keys)

    with psycopg.connect(database_url) as connection:
        if isinstance(embedder, DeepInfraEmbedder):
            setting = connection.execute(
                "select value #>> '{}' from public.settings where key = 'embedding_model'"
            ).fetchone()
            if setting and setting[0]:
                embedder.model = setting[0]
        if args.embed_again:
            connection.execute("update public.fact_question_forms set embedding = null")
            connection.execute("update public.passages set embedding_en = null")
        if args.tuned_settings:
            tuned_settings(connection)
        report = Ingest(connection, embedder).run(
            documents=not args.skip_documents, facts=not args.skip_facts
        )
    print(f"Done: {report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
