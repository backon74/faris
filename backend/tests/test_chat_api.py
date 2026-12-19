import json

from fastapi.testclient import TestClient

from app.main import create_app
from app.models.api import MetaEvent, StateEvent, TokenEvent
from tests.test_app import DownDatabase


class ScriptedPipeline:
    def __init__(self):
        self.requests = []

    async def run(self, request, user, conversation_id):
        self.requests.append((request, user, conversation_id))
        yield "state", StateEvent()
        yield "meta", MetaEvent(path="rag")
        yield "token", TokenEvent(text="مرحبا [P1]")


def parse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        name, data = block.split("\n")
        events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


def test_chat_streams_server_sent_events_for_guests(config):
    pipeline = ScriptedPipeline()
    with TestClient(
        create_app(config, db=DownDatabase("postgresql://localhost/none"), pipeline=pipeline)
    ) as client:
        response = client.post(
            "/api/v1/chat",
            json={"question": "Hi", "conversation_id": None, "history": [], "ui_language": "ar"},
        )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert parse(response.text) == [
        ("state", {"state": "thinking"}),
        ("meta", {"path": "rag"}),
        ("token", {"text": "مرحبا [P1]"}),
    ]
    assert pipeline.requests[0][1] is None


def test_an_empty_question_is_a_422_before_the_stream(config):
    with TestClient(
        create_app(config, db=DownDatabase("postgresql://localhost/none"), pipeline=ScriptedPipeline())
    ) as client:
        response = client.post("/api/v1/chat", json={"question": "", "ui_language": "en"})
    assert response.status_code == 422


def test_a_bad_token_is_a_401_not_a_guest(config):
    with TestClient(
        create_app(config, db=DownDatabase("postgresql://localhost/none"), pipeline=ScriptedPipeline())
    ) as client:
        response = client.post(
            "/api/v1/chat",
            json={"question": "Hi", "ui_language": "en"},
            headers={"Authorization": "Bearer nope"},
        )
    assert response.status_code == 401
