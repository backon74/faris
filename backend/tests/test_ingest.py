"""Loads data/ into a local test database with fake embeddings.

Needs TEST_DATABASE_URL: a local database with the migrations in
supabase/migrations applied and no data loaded yet (for example right after
`supabase db reset`). Every test runs in a transaction that is rolled back.
"""

import csv
import json
import os
import shutil
from pathlib import Path

import psycopg
import pytest

from app.services.embeddings import FakeEmbedder, to_pgvector
from scripts.ingest import DATA, Ingest, read_csv, tuned_settings

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")

PAGE = """---
url: https://aubh.edu.bh/methods-of-payment/
fetched: 2026-12-19
---

# Methods of Payment

Pay your tuition online in the Student Portal with any major debit or credit card. This is the main way to pay,
and the payment reaches your account on the same day, so you can register for your courses as soon as the
portal shows it. Keep the receipt until the end of the semester.

## Bank transfer

Send the proof of payment to the Finance Department with your student ID number and your full name. The
department checks it by hand, so a transfer can take some days before the portal shows it, and you should
not wait until the last day of the payment period.
"""


@pytest.fixture
def data(tmp_path: Path) -> Path:
    shutil.copytree(DATA / "facts", tmp_path / "facts")
    # As if nobody has checked the Arabic yet.
    path = tmp_path / "facts" / "facts.csv"
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows({**row, "checked_by": ""} for row in rows)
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
    # A short page is one passage, with its headings in the text.
    assert count(db, "passages", "heading = 'Methods of Payment' and text_en like '%Bank transfer%'") == 1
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


def by_staff(db):
    """Writes as the dashboard does, with the id of the staff member."""
    staff = "00000000-0000-4000-a000-0000000000d1"
    db.execute("insert into auth.users (id, email) values (%s, 'staff@example.com')", (staff,))
    db.execute("select set_config('app.actor_id', %s, true)", (staff,))


def test_what_staff_wrote_in_the_dashboard_is_kept(db, data):
    Ingest(db, FakeEmbedder(), data).run()
    by_staff(db)
    db.execute(
        """insert into public.facts (fact_key, category, answer_en, answer_ar, office_id, source_url, last_verified, status)
           select 'gym_hours', 'facility_hours', 'The gym opens at 8.', 'يفتح النادي الساعة ٨.', id,
                  'https://aubh.edu.bh/athletics/', '2026-12-20', 'published' from public.offices limit 1"""
    )
    db.execute(
        "update public.facts set answer_en = 'Changed by staff.' where fact_key = 'registrar_location'"
    )
    db.execute("update public.offices set phone = '+973 0000 0000' where name_en = 'Registrar’s Office'")
    db.execute("select set_config('app.actor_id', '', true)")

    report = Ingest(db, FakeEmbedder(), data).run()
    assert "facts archived" not in report.counts
    assert report.counts["facts kept as in the dashboard"] == 1
    assert count(db, "facts", "fact_key = 'gym_hours' and status = 'published'") == 1
    assert count(db, "facts", "answer_en = 'Changed by staff.'") == 1
    assert count(db, "offices", "phone = '+973 0000 0000'") == 1


def test_only_the_documents_can_be_loaded(db, data):
    report = Ingest(db, FakeEmbedder(), data).run(facts=False)
    assert count(db, "facts") == 0 and report.counts["documents"] == 1


def test_a_passage_says_who_it_is_for(db, data):
    page = data / "sources" / "pages" / "methods-of-payment.md"
    page.write_text(
        PAGE.replace("fetched: 2026-12-19\n", 'fetched: 2026-12-19\napplies_to: {"major": ["finance"]}\n'),
        encoding="utf-8",
    )
    Ingest(db, FakeEmbedder(), data).run()
    assert count(db, "passages", """applies_to = '{"major": ["finance"]}'""") == 1


def test_the_tuned_settings_are_written(db):
    tuned_settings(db)
    for row in read_csv(DATA / "settings.csv"):
        value = db.execute("select value from public.settings where key = %s", (row["key"],)).fetchone()[0]
        assert value == json.loads(row["value"])
