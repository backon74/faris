"""Auth and Access Control (design contract, Sections 1 and 5).

Supabase Auth signs access tokens with an asymmetric key (ES256), published
at the project's JWKS URL. The API checks the signature, expiry, audience
and issuer of every token. Staff roles come from the user_role claim that
the Custom Access Token hook adds.

Guests send no token, and every answering endpoint works without one (the
guest rule). A token that is sent but fails the checks is a 401, never a
silent guest.
"""

from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

StaffRole = Literal["staff_editor", "admin"]
STAFF_ROLES: tuple[StaffRole, ...] = ("staff_editor", "admin")
ALGORITHMS = ["ES256", "RS256"]


@dataclass(frozen=True)
class User:
    id: UUID
    role: StaffRole | None


class InvalidToken(Exception):
    pass


CLOCK_LEEWAY_SECONDS = 30


class TokenVerifier:
    def __init__(self, supabase_url: str):
        base = supabase_url.rstrip("/")
        self.issuer = f"{base}/auth/v1"
        self._keys = jwt.PyJWKClient(f"{self.issuer}/.well-known/jwks.json", cache_keys=True, lifespan=3600)

    def verify(self, token: str) -> User:
        try:
            key = self._keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                audience="authenticated",
                issuer=self.issuer,
                options={"require": ["exp", "sub", "aud", "iss"]},
                # A token made a moment ago can look a few seconds early when
                # this computer's clock is behind Supabase's.
                leeway=CLOCK_LEEWAY_SECONDS,
            )
            user_id = UUID(claims["sub"])
        except (jwt.PyJWTError, ValueError) as error:
            raise InvalidToken(str(error)) from error
        role = claims.get("user_role")
        return User(id=user_id, role=role if role in STAFF_ROLES else None)


bearer = HTTPBearer(auto_error=False, description="Supabase access token. Guests send none.")


async def optional_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User | None:
    if credentials is None:
        return None
    verifier: TokenVerifier = request.app.state.verifier
    try:
        return await run_in_threadpool(verifier.verify, credentials.credentials)
    except InvalidToken:
        raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}) from None


async def require_student(user: Annotated[User | None, Depends(optional_user)]) -> User:
    """Any signed-in user (students; staff are students too)."""
    if user is None:
        raise HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    return user


def require_role(*roles: StaffRole):
    async def dependency(user: Annotated[User, Depends(require_student)]) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Not allowed")
        return user

    return dependency


require_staff = require_role("staff_editor", "admin")
require_admin = require_role("admin")
