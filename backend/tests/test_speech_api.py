import httpx
from fastapi.testclient import TestClient

from app.config import Config
from app.main import create_app
from app.services.speech import API, Speech
from tests.test_app import DownDatabase


def app_with(config: Config, handler=None):
    client = httpx.AsyncClient(
        base_url=API, transport=httpx.MockTransport(handler or (lambda r: httpx.Response(500)))
    )
    return create_app(
        config,
        db=DownDatabase("postgresql://localhost/none"),
        pipeline=object(),
        speech_service=Speech(config, client),
    )


def voiced(config: Config) -> Config:
    return config.model_copy(
        update={"elevenlabs_api_key": "k", "elevenlabs_voice_en": "ve", "elevenlabs_voice_ar": "va"}
    )


def test_without_a_key_speech_is_503(config):
    with TestClient(app_with(config)) as client:
        assert (
            client.post("/api/v1/speech/synthesize", json={"text": "Hi", "language": "en"}).status_code == 503
        )
        files = {"audio": ("q.webm", b"123", "audio/webm")}
        assert client.post("/api/v1/speech/transcribe", files=files).status_code == 503


def test_transcribe_sends_the_audio_to_scribe(config):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"], seen["key"] = request.url.path, request.headers["xi-api-key"]
        seen["body"] = request.content
        return httpx.Response(200, json={"text": " متى التسجيل؟ ", "language_code": "ara"})

    with TestClient(app_with(voiced(config), handler)) as client:
        response = client.post(
            "/api/v1/speech/transcribe", files={"audio": ("q.webm", b"RIFF-audio", "audio/webm")}
        )
    assert response.json() == {"text": "متى التسجيل؟", "language": "ar"}
    assert seen["path"] == "/v1/speech-to-text" and seen["key"] == "k" and b"RIFF-audio" in seen["body"]


def test_transcribe_checks_the_upload(config):
    with TestClient(app_with(voiced(config))) as client:
        assert (
            client.post(
                "/api/v1/speech/transcribe", files={"audio": ("q.txt", b"x", "text/plain")}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/speech/transcribe", files={"audio": ("q.webm", b"", "audio/webm")}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/speech/transcribe", files={"audio": ("q.webm", b"x", "audio/webm")}
            ).status_code
            == 502
        )


def test_synthesize_streams_mp3_in_the_voice_of_the_language(config):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/text-to-speech/va"
        return httpx.Response(200, content=b"ID3mp3")

    with TestClient(app_with(voiced(config), handler)) as client:
        response = client.post("/api/v1/speech/synthesize", json={"text": "مرحبا", "language": "ar"})
    assert response.status_code == 200 and response.headers["content-type"] == "audio/mpeg"
    assert response.content == b"ID3mp3"
