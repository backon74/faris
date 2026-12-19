"""Loads data/ into a local test database with fake embeddings.

Needs TEST_DATABASE_URL: a local database with the migrations in
supabase/migrations applied and no data loaded yet (for example right after
`supabase db reset`). Every test runs in a transaction that is rolled back.
"""

import os
import shutil
from pathlib import Path

import psycopg
import pytest

from app.services.embeddings import FakeEmbedder, to_pgvector
from scripts.ingest import DATA, Ingest

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")

PAGE = """---
url: https://aubh.edu.bh/methods-of-payment/
fetched: 2026-12-19
---

# Methods of Payment

Pay your tuition online in the Student Portal with any major debit or credit card.

## Bank transfer

Send the proof of payment to the Finance Department.
"""


@pytest.fixture
def data(tmp_path: Path) -> Path:
    shutil.copytree(DATA / "facts", tmp_path / "facts")
    sources = tmp_path / "sources"
    (sources / "pages").mkdir(parents=True)
    rows = (DATA / "sources" / "sources.csv").read_text(encoding="utf-8").splitlines()
    (sources / "sources.csv").write_text(
        "\n".join([rows[0], *[row for row in rows if row.startswith("methods-of-payment,")]]) + "\n",
        encoding="utf-8",
    )
    (sources / "pages" / "methods-of-payment.md").write_text(PAGE, encoding="utf-8")
    return tmp_path


@pytest.fixture
def db():
    with psycopg.connect(DATABASE_URL) as connection:
        # Opens the outer transaction. Without it, Ingest.run() commits its own.
        connection.execute("select 1")
        yield connection
        connection.rollback()


def count(db, table: str, where: str = "true") -> int:
    return db.execute(f"select count(*) from public.{table} where {where}").fetchone()[0]


def test_loads_terms_offices_facts_and_passages(db, data):
    report = Ingest(db, FakeEmbedder(), data).run()
    assert count(db, "terms", "code in ('FA26', 'SP27', 'SU27')") == 3
    assert count(db, "facts", "status = 'draft'") == 17
    assert count(db, "fact_question_forms", "embedding is null") == 0
    assert count(db, "passages") == 2
    assert count(db, "passages", "heading = 'Bank transfer'") == 1
    assert report.counts["facts draft"] == 17


def test_running_again_changes_nothing(db, data):
    Ingest(db, FakeEmbedder(), data).run()
    audit_before = count(db, "audit_log")
    report = Ingest(db, FakeEmbedder(), data).run()
    assert "texts embedded" not in report.counts
    assert "question forms written" not in report.counts
    assert "passages written" not in report.counts
    assert count(db, "audit_log") == audit_before


def test_a_checked_fact_is_published_and_found_by_match_facts(db, data):
    facts = data / "facts" / "facts.csv"
    lines = facts.read_text(encoding="utf-8").splitlines()
    lines = [line + "Hana" if line.startswith("registrar_location,") else line for line in lines]
    facts.write_text("\n".join(lines) + "\n", encoding="utf-8")
    Ingest(db, FakeEmbedder(), data).run()

    question = to_pgvector(FakeEmbedder().embed(["Where is the Registrar’s Office?"])[0])
    best = db.execute(
        """select f.fact_key, m.similarity from public.match_facts(%s::extensions.vector, '{}', null, 1) m
           join public.facts f on f.id = m.fact_id""",
        (question,),
    ).fetchone()
    assert best[0] == "registrar_location"
    assert best[1] > 0.99


def test_a_fact_removed_from_the_csv_is_archived(db, data):
    Ingest(db, FakeEmbedder(), data).run()
    facts = data / "facts" / "facts.csv"
    lines = facts.read_text(encoding="utf-8").splitlines()
    facts.write_text(
        "\n".join(line for line in lines if not line.startswith("grades_release,")) + "\n", encoding="utf-8"
    )
    report = Ingest(db, FakeEmbedder(), data).run()
    assert report.counts["facts archived"] == 2
    assert count(db, "facts", "fact_key = 'grades_release' and status = 'archived'") == 2


def test_an_unknown_office_stops_the_load(db, data):
    facts = data / "facts" / "facts.csv"
    facts.write_text(
        facts.read_text(encoding="utf-8").replace("Registrar’s Office", "Nowhere Office", 1), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="unknown office"):
        Ingest(db, FakeEmbedder(), data).run()
