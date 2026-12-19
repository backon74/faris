"""/ratings and /me against a migrated test database."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.auth import User, optional_user
from app.services.db import Database
from tests.conftest import TEST_DATABASE_URL, needs_database

pytestmark = needs_database
ME = UUID("00000000-0000-4000-a000-0000000000d1")
OTHER = UUID("00000000-0000-4000-a000-0000000000d2")


def raw(sql: str, *params):
    import psycopg

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as connection:
        return (
            connection.execute(sql, params).fetchall()
            if "returning" in sql or sql.startswith("select")
            else connection.execute(sql, params)
        )


@pytest.fixture
def client(config):
    for user in (ME, OTHER):
        raw(
            "insert into auth.users (id, email) values (%s, %s) on conflict do nothing",
            user,
            f"{user}@example.com",
        )
    app = create_app(config, db=Database(TEST_DATABASE_URL, max_size=2), pipeline=object())
    current = {"user": User(id=ME, role=None)}
    app.dependency_overrides[optional_user] = lambda: current["user"]
    with TestClient(app) as test_client:
        test_client.current = current
        yield test_client
    raw("delete from auth.users where id in (%s, %s)", ME, OTHER)
    raw("delete from public.query_logs where question_text = 'rating test'")


def test_ratings_set_and_replace_the_rating(client):
    [(log_id,)] = raw(
        "insert into public.query_logs (question_text, path) values ('rating test', 'rag') returning id"
    )
    client.current["user"] = None  # guests can rate
    assert client.post("/api/v1/ratings", json={"log_id": str(log_id), "rating": 1}).status_code == 204
    assert client.post("/api/v1/ratings", json={"log_id": str(log_id), "rating": -1}).status_code == 204
    assert raw("select rating from public.query_logs where id = %s", log_id) == [(-1,)]
    assert client.post("/api/v1/ratings", json={"log_id": str(uuid4()), "rating": 1}).status_code == 404
    assert client.post("/api/v1/ratings", json={"log_id": str(log_id), "rating": 0}).status_code == 422


def test_me_needs_a_token(client):
    client.current["user"] = None
    assert client.get("/api/v1/me/profile").status_code == 401
    assert client.get("/api/v1/me/conversations").status_code == 401


def test_the_profile_lifecycle(client):
    assert client.get("/api/v1/me/profile").status_code == 404
    body = {
        "nationality": "saudi",
        "residency": "non_resident",
        "major": None,
        "year": 2,
        "is_commuter": True,
        "preferred_language": "ar",
    }
    assert client.put("/api/v1/me/profile", json=body).status_code == 422  # no consent the first time
    saved = client.put("/api/v1/me/profile", json=body | {"consent": True})
    assert saved.status_code == 200
    assert saved.json() | {"consent_at": None} == body | {"consent_at": None}
    changed = client.put("/api/v1/me/profile", json=body | {"nationality": None}).json()
    assert changed["nationality"] is None and changed["consent_at"] == saved.json()["consent_at"]
    assert client.get("/api/v1/me/profile").json() == changed
    assert client.delete("/api/v1/me/profile").status_code == 204
    assert client.get("/api/v1/me/profile").status_code == 404


def test_conversations_are_listed_newest_first_and_only_for_their_owner(client):
    [(office,)] = raw("select id from public.offices where name_en = 'Registrar’s Office'")
    [(older,)] = raw(
        "insert into public.conversations (user_id, created_at) values (%s, now() - interval '1 day') returning id",
        ME,
    )
    [(newer,)] = raw("insert into public.conversations (user_id) values (%s) returning id", ME)
    [(theirs,)] = raw("insert into public.conversations (user_id) values (%s) returning id", OTHER)
    for conversation, question in ((older, "First chat"), (newer, "متى التسجيل؟"), (theirs, "Not mine")):
        raw(
            "insert into public.messages (conversation_id, sender, content, created_at) values (%s, 'student', %s, now() - interval '1 minute')",
            conversation,
            question,
        )
    raw(
        """insert into public.messages (conversation_id, sender, content, path, sources, referral_office_id)
           values (%s, 'faris', 'لهذا السؤال، يرجى التواصل مع: مكتب التسجيل.', 'referral', '[]', %s)""",
        newer,
        office,
    )
    listed = client.get("/api/v1/me/conversations").json()
    assert [(c["id"], c["first_question"]) for c in listed] == [
        (str(newer), "متى التسجيل؟"),
        (str(older), "First chat"),
    ]
    messages = client.get(f"/api/v1/me/conversations/{newer}").json()
    assert [m["sender"] for m in messages] == ["student", "faris"]
    assert "log_id" not in messages[1]
    assert (
        messages[1]["referral"]["office"] == "مكتب التسجيل"
        and messages[1]["referral"]["email"] == "registrar@aubh.edu.bh"
    )
    assert messages[0]["referral"] is None and messages[0]["sources"] is None
    assert client.get(f"/api/v1/me/conversations/{theirs}").status_code == 404
    assert client.get(f"/api/v1/me/conversations/{uuid4()}").status_code == 404
