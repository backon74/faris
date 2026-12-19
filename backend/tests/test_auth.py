import time
from typing import Annotated
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.services.auth import (
    TokenVerifier,
    User,
    optional_user,
    require_admin,
    require_staff,
    require_student,
)

ISSUER = "https://example.supabase.co/auth/v1"
KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


class FakeKeys:
    """Stands in for the JWKS endpoint: always returns our public key."""

    class Key:
        key = KEY.public_key()

    def get_signing_key_from_jwt(self, token: str):
        return self.Key()


def token(key=KEY, **claims) -> str:
    now = int(time.time())
    payload = {
        "sub": str(uuid4()),
        "aud": "authenticated",
        "iss": ISSUER,
        "exp": now + 600,
        "iat": now,
    } | claims
    return jwt.encode({k: v for k, v in payload.items() if v is not None}, key, algorithm="ES256")


@pytest.fixture
def client() -> TestClient:
    verifier = TokenVerifier("https://example.supabase.co")
    verifier._keys = FakeKeys()
    app = FastAPI()
    app.state.verifier = verifier

    @app.get("/anyone")
    async def anyone(user: Annotated[User | None, Depends(optional_user)]):
        return {"user": None if user is None else str(user.id), "role": user and user.role}

    @app.get("/student")
    async def student(user: Annotated[User, Depends(require_student)]):
        return {"role": user.role}

    @app.get("/staff")
    async def staff(user: Annotated[User, Depends(require_staff)]):
        return {"role": user.role}

    @app.get("/admin")
    async def admin(user: Annotated[User, Depends(require_admin)]):
        return {"role": user.role}

    return TestClient(app)


def auth(value: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {value}"}


def test_guests_need_no_token(client):
    assert client.get("/anyone").json() == {"user": None, "role": None}


def test_a_student_token_gives_the_user_without_a_role(client):
    response = client.get("/anyone", headers=auth(token(sub="00000000-0000-4000-a000-000000000001")))
    assert response.json() == {"user": "00000000-0000-4000-a000-000000000001", "role": None}


def test_the_staff_role_comes_from_the_user_role_claim(client):
    assert client.get("/staff", headers=auth(token(user_role="staff_editor"))).json() == {
        "role": "staff_editor"
    }


def test_an_unknown_role_is_ignored(client):
    assert client.get("/anyone", headers=auth(token(user_role="superuser"))).json()["role"] is None


@pytest.mark.parametrize(
    "bad_token",
    [
        token(exp=int(time.time()) - 60),
        token(aud="anon"),
        token(iss="https://evil.example/auth/v1"),
        token(key=OTHER_KEY),
        token(sub=None),
        "not-a-token",
    ],
    ids=["expired", "audience", "issuer", "signature", "no subject", "garbage"],
)
def test_a_bad_token_is_rejected_not_treated_as_a_guest(client, bad_token):
    response = client.get("/anyone", headers=auth(bad_token))
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or expired token"}


def test_student_endpoints_need_a_token(client):
    assert client.get("/student").status_code == 401


def test_staff_endpoints_refuse_students(client):
    assert client.get("/staff", headers=auth(token())).status_code == 403


def test_admin_endpoints_refuse_staff_editors(client):
    assert client.get("/admin", headers=auth(token(user_role="staff_editor"))).status_code == 403
    assert client.get("/admin", headers=auth(token(user_role="admin"))).status_code == 200


def test_a_token_from_a_clock_slightly_ahead_is_accepted(client):
    now = int(time.time())
    response = client.get("/student", headers=auth(token(iat=now + 10)))
    assert response.status_code == 200
