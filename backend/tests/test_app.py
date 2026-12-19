from fastapi.testclient import TestClient

from app.main import create_app
from app.services.db import Database
from tests.conftest import TEST_DATABASE_URL, needs_database


class DownDatabase(Database):
    async def open(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def ping(self) -> None:
        raise ConnectionError("down")


def test_health_answers_without_the_database(config):
    with TestClient(
        create_app(config, db=DownDatabase("postgresql://localhost/none"), pipeline=object())
    ) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok"}
        response = client.get("/api/v1/health/db")
        assert response.status_code == 503
        assert response.json() == {"detail": "The database is not reachable"}


def test_cors_allows_the_web_app_and_the_auth_header(config):
    with TestClient(
        create_app(config, db=DownDatabase("postgresql://localhost/none"), pipeline=object())
    ) as client:
        for origin in ("http://localhost:3000", "https://faris-git-main-team.vercel.app"):
            response = client.options(
                "/api/v1/health",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )
            assert response.headers["access-control-allow-origin"] == origin
        refused = client.options(
            "/api/v1/health",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
        )
        assert "access-control-allow-origin" not in refused.headers


@needs_database
def test_health_db_reaches_the_database(config):
    with TestClient(create_app(config, db=Database(TEST_DATABASE_URL), pipeline=object())) as client:
        assert client.get("/api/v1/health/db").json() == {"status": "ok"}
