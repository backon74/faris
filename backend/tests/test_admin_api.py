"""Admin API against a migrated test database, with FakeEmbedder."""

from datetime import date, timedelta
from uuid import UUID, uuid4

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.auth import User, optional_user
from app.services.db import Database
from app.services.embeddings import FakeEmbedder
from app.services.refresh import refresh
from tests.conftest import TEST_DATABASE_URL, needs_database

pytestmark = needs_database
STAFF = UUID("00000000-0000-4000-a000-0000000000e1")
ADMIN = UUID("00000000-0000-4000-a000-0000000000e2")


def raw(query: str, *params):
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as connection:
        cursor = connection.execute(query, params)
        return cursor.fetchall() if cursor.description else None


@pytest.fixture
def client(config):
    for user in (STAFF, ADMIN):
        raw(
            "insert into auth.users (id, email) values (%s, %s) on conflict do nothing",
            user,
            f"{user}@example.com",
        )
    app = create_app(
        config, db=Database(TEST_DATABASE_URL, max_size=3), pipeline=object(), embedder=FakeEmbedder()
    )
    who = {"user": User(id=STAFF, role="staff_editor")}
    app.dependency_overrides[optional_user] = lambda: who["user"]
    with TestClient(app) as test_client:
        test_client.who = who
        yield test_client
    raw("delete from public.facts where fact_key like 'test_%%'")
    raw("delete from public.documents where source_url like 'https://test.example/%%'")
    raw("delete from public.offices where name_en like 'Test %%'")
    raw("delete from public.terms where code = 'TT99'")
    raw("delete from public.query_logs where question_text like 'admin test%%'")
    raw("delete from public.audit_log where actor_id in (%s, %s)", STAFF, ADMIN)
    raw("delete from auth.users where id in (%s, %s)", STAFF, ADMIN)


def office_id() -> str:
    return str(raw("select id from public.offices where name_en = 'Registrar’s Office'")[0][0])


def fact_body(**changes):
    return {
        "fact_key": "test_library_hours",
        "category": "facility_hours",
        "answer_en": "The library opens at 8:00.",
        "answer_ar": "تفتح المكتبة الساعة ٨:٠٠.",
        "headline_en": "8:00",
        "office_id": office_id(),
        "source_url": "https://aubh.edu.bh/library/",
        "last_verified": "2026-12-19",
        "status": "published",
        "applies_to": {"residency": ["resident"]},
        "question_forms": [{"language": "en", "text": "When does the library open?"}],
    } | changes


def test_roles(client):
    client.who["user"] = None
    assert client.get("/api/v1/admin/facts").status_code == 401
    client.who["user"] = User(id=uuid4(), role=None)
    assert client.get("/api/v1/admin/facts").status_code == 403
    client.who["user"] = User(id=STAFF, role="staff_editor")
    assert client.get("/api/v1/admin/facts").status_code == 200
    assert client.get("/api/v1/admin/settings").status_code == 403
    assert client.post("/api/v1/admin/ingest").status_code == 403


def test_the_fact_lifecycle_is_audited_and_embeds_question_forms(client):
    created = client.post("/api/v1/admin/facts", json=fact_body())
    assert created.status_code == 201, created.text
    fact = created.json()
    assert fact["question_forms"] == [{"language": "en", "text": "When does the library open?"}]
    assert fact["applies_to"] == {"residency": ["resident"]}
    assert raw(
        "select count(*) from public.fact_question_forms where fact_id = %s and embedding is not null",
        fact["id"],
    ) == [(1,)]
    assert raw(
        "select action, actor_id from public.audit_log where table_name = 'facts' and record_id = %s",
        fact["id"],
    ) == [("insert", STAFF)]

    forms = [
        {"language": "en", "text": "When does the library open?"},
        {"language": "ar", "text": "متى تفتح المكتبة؟"},
    ]
    changed = client.patch(
        f"/api/v1/admin/facts/{fact['id']}",
        json={"answer_en": "The library opens at 7:30.", "question_forms": forms},
    )
    assert changed.status_code == 200
    assert (
        changed.json()["answer_en"] == "The library opens at 7:30."
        and len(changed.json()["question_forms"]) == 2
    )
    assert raw(
        "select count(*) from public.fact_question_forms where fact_id = %s and embedding is not null",
        fact["id"],
    ) == [(2,)]

    assert (
        client.post("/api/v1/admin/facts", json=fact_body()).status_code == 409
    )  # same published key and term
    assert (
        client.post(
            "/api/v1/admin/facts", json=fact_body(fact_key="test_other", office_id=str(uuid4()))
        ).status_code
        == 422
    )
    assert client.post("/api/v1/admin/facts", json=fact_body(fact_key="Bad Key")).status_code == 422
    assert [
        f["id"]
        for f in client.get("/api/v1/admin/facts?status=published&category=facility_hours").json()
        if f["fact_key"] == "test_library_hours"
    ] == [fact["id"]]

    assert client.delete(f"/api/v1/admin/facts/{fact['id']}").status_code == 204
    assert client.get(f"/api/v1/admin/facts/{fact['id']}").status_code == 404
    assert client.patch(f"/api/v1/admin/facts/{fact['id']}", json={"status": "draft"}).status_code == 404
    assert [
        row[0]
        for row in raw(
            "select action from public.audit_log where table_name = 'facts' and record_id = %s order by id",
            fact["id"],
        )
    ] == ["insert", "update", "delete"]


def test_offices_terms_and_documents(client):
    office = client.post(
        "/api/v1/admin/offices",
        json={"name_en": "Test Office", "name_ar": "مكتب تجريبي", "email": "t@aubh.edu.bh"},
    )
    assert office.status_code == 201
    office = office.json()
    assert (
        client.patch(f"/api/v1/admin/offices/{office['id']}", json={"phone": "+973 1700 0000"}).json()[
            "phone"
        ]
        == "+973 1700 0000"
    )

    assert (
        client.post(
            "/api/v1/admin/terms",
            json={
                "code": "TT99",
                "name_en": "Test",
                "name_ar": "تجربة",
                "starts_on": "2099-02-01",
                "ends_on": "2099-01-01",
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/admin/terms",
            json={
                "code": "TT99",
                "name_en": "Test",
                "name_ar": "تجربة",
                "starts_on": "2099-01-01",
                "ends_on": "2099-02-01",
            },
        ).status_code
        == 201
    )
    assert (
        client.patch("/api/v1/admin/terms/TT99", json={"name_en": "Test term"}).json()["name_en"]
        == "Test term"
    )

    document = client.post(
        "/api/v1/admin/documents",
        json={
            "title_en": "Test page",
            "title_ar": "صفحة",
            "doc_type": "web",
            "source_url": "https://test.example/page",
            "office_id": office["id"],
            "term_code": "TT99",
            "last_verified": "2026-12-19",
        },
    )
    assert (
        document.status_code == 201
        and document.json()["passages"] == 0
        and document.json()["status"] == "draft"
    )
    document = document.json()
    assert (
        client.patch(f"/api/v1/admin/documents/{document['id']}", json={"status": "published"}).json()[
            "status"
        ]
        == "published"
    )

    assert (
        client.delete(f"/api/v1/admin/offices/{office['id']}").status_code == 422
    )  # still used by the document
    assert client.delete("/api/v1/admin/terms/TT99").status_code == 422
    assert client.delete(f"/api/v1/admin/documents/{document['id']}").status_code == 204
    assert client.delete(f"/api/v1/admin/offices/{office['id']}").status_code == 204
    assert client.delete("/api/v1/admin/terms/TT99").status_code == 204
    assert client.delete("/api/v1/admin/terms/TT99").status_code == 404


def test_the_review_queue_and_stats(client):
    today = date.today()
    ids = {}
    for name, path, rating, failed in (
        ("referral", "referral", None, True),
        ("low", "rag", -1, False),
        ("good", "rag", 1, False),
    ):
        ids[name] = raw(
            "insert into public.query_logs (question_text, path, rating, citation_failed, log_date, total_ms) values (%s, %s, %s, %s, %s, 1000) returning id",
            f"admin test {name}",
            path,
            rating,
            failed,
            today,
        )[0][0]
    queue = [
        item
        for item in client.get("/api/v1/admin/review").json()
        if item["question_text"].startswith("admin test")
    ]
    assert {item["id"] for item in queue} == {str(ids["referral"]), str(ids["low"])}
    assert (
        client.patch(f"/api/v1/admin/review/{ids['low']}", json={"review_status": "resolved"}).json()[
            "review_status"
        ]
        == "resolved"
    )
    assert str(ids["low"]) not in {item["id"] for item in client.get("/api/v1/admin/review").json()}
    assert str(ids["low"]) in {
        item["id"] for item in client.get("/api/v1/admin/review?status=resolved").json()
    }
    assert (
        client.patch(f"/api/v1/admin/review/{ids['good']}", json={"review_status": "resolved"}).status_code
        == 404
    )

    [day] = [
        d
        for d in client.get(f"/api/v1/admin/stats?from={today - timedelta(days=1)}&to={today}").json()
        if d["day"] == str(today)
    ]
    assert (day["rag"], day["referral"], day["helpful"], day["not_helpful"], day["citation_failed"]) >= (
        2,
        1,
        1,
        1,
        1,
    )
    assert client.get(f"/api/v1/admin/stats?from={today}&to={today - timedelta(days=1)}").status_code == 422


def test_settings_are_admin_only_and_checked(client):
    client.who["user"] = User(id=ADMIN, role="admin")
    before = client.get("/api/v1/admin/settings").json()
    assert before["passages_k"] == 10
    assert client.put("/api/v1/admin/settings", json={"fact_threshold": 1.5}).status_code == 422
    assert client.put("/api/v1/admin/settings", json={"unknown": 1}).status_code == 422
    assert client.put("/api/v1/admin/settings", json={"passages_k": 6}).json()["passages_k"] == 6
    assert raw(
        "select new_row -> 'value' from public.audit_log where table_name = 'settings' and record_id = 'passages_k' and actor_id = %s",
        ADMIN,
    ) == [(6,)]
    client.put("/api/v1/admin/settings", json={"passages_k": before["passages_k"]})


def test_refresh_rebuilds_passages_of_published_documents(client):
    office = office_id()
    for url, status in (
        ("https://test.example/ok", "published"),
        ("https://test.example/gone", "published"),
        ("https://test.example/draft", "draft"),
    ):
        raw(
            "insert into public.documents (title_en, title_ar, doc_type, source_url, office_id, last_verified, status) values ('T', 'ت', 'web', %s, %s, '2026-01-01', %s)",
            url,
            office,
            status,
        )
    raw(
        "update public.documents set status = 'archived' where source_url not like 'https://test.example/%%' and status = 'published'"
    )
    page = (
        "<html><body><article><h1>Tuition</h1><p>"
        + "Students pay tuition through the student portal each term. " * 20
        + "</p></article></body></html>"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/ok":
            return httpx.Response(200, html=page)
        return httpx.Response(404)

    try:
        report = refresh(
            TEST_DATABASE_URL,
            "service_role",
            FakeEmbedder(),
            ADMIN,
            client=httpx.Client(transport=httpx.MockTransport(handler)),
        )
    finally:
        raw(
            "update public.documents set status = 'published' where source_url not like 'https://test.example/%%' and status = 'archived'"
        )
    assert report.documents == 1 and report.passages_written >= 1
    assert list(report.failed) == ["https://test.example/gone"]
    [(passages, verified)] = raw(
        "select (select count(*) from public.passages p where p.document_id = d.id), d.last_verified from public.documents d where source_url = 'https://test.example/ok'"
    )
    assert passages >= 1 and verified != date(2026, 1, 1)
    assert raw(
        "select count(*) from public.audit_log where table_name = 'documents' and actor_id = %s and action = 'update'",
        ADMIN,
    ) == [(1,)]
    assert refresh(TEST_DATABASE_URL, "service_role", FakeEmbedder(), ADMIN, document_id=uuid4()) is None
