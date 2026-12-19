"""The signed-in student's own data (design contract, Section 5):
/me/profile and /me/conversations."""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.models.api import ConversationSummary, Profile, ProfileRequest, Referral, SavedMessage
from app.pipeline.referral import to_referral
from app.services.auth import User, require_student

router = APIRouter(prefix="/me", tags=["me"])
Student = Annotated[User, Depends(require_student)]
FIELDS = ("nationality", "residency", "major", "year", "is_commuter", "preferred_language")
ARABIC = re.compile(r"[؀-ۿ]")


@router.get("/profile")
async def get_profile(user: Student, request: Request) -> Profile:
    async with request.app.state.db.connection() as connection:
        row = await (
            await connection.execute(
                f"select {', '.join(FIELDS)}, consent_at from public.profiles where user_id = %s", (user.id,)
            )
        ).fetchone()
    if row is None:
        raise HTTPException(404, "No profile")
    return Profile(**row)


@router.put("/profile")
async def put_profile(body: ProfileRequest, user: Student, request: Request) -> Profile:
    """Every field is sent; null clears it. The first save needs consent: true (FR15)."""
    values = [getattr(body, field) for field in FIELDS]
    async with request.app.state.db.transaction() as connection:
        exists = await (
            await connection.execute("select 1 from public.profiles where user_id = %s", (user.id,))
        ).fetchone()
        if exists is None and body.consent is not True:
            raise HTTPException(422, "consent must be true the first time a profile is saved")
        if exists is None:
            sql = f"""insert into public.profiles (user_id, {", ".join(FIELDS)}, consent_at)
                      values (%s, {", ".join(["%s"] * len(FIELDS))}, now())
                      returning {", ".join(FIELDS)}, consent_at"""
            params = (user.id, *values)
        else:
            sql = f"""update public.profiles set {", ".join(f"{f} = %s" for f in FIELDS)}
                      where user_id = %s returning {", ".join(FIELDS)}, consent_at"""
            params = (*values, user.id)
        row = await (await connection.execute(sql, params)).fetchone()
    return Profile(**row)


@router.delete("/profile", status_code=204, response_class=Response)
async def delete_profile(user: Student, request: Request) -> Response:
    async with request.app.state.db.connection() as connection:
        await connection.execute("delete from public.profiles where user_id = %s", (user.id,))
    return Response(status_code=204)


@router.get("/conversations")
async def conversations(user: Student, request: Request) -> list[ConversationSummary]:
    """Own conversations, newest first."""
    async with request.app.state.db.connection() as connection:
        rows = await (
            await connection.execute(
                """select c.id, c.created_at, first.content as first_question
                   from public.conversations c
                   join lateral (
                     select content from public.messages m
                     where m.conversation_id = c.id and m.sender = 'student'
                     order by m.created_at limit 1
                   ) first on true
                   where c.user_id = %s
                   order by c.created_at desc""",
                (user.id,),
            )
        ).fetchall()
    return [ConversationSummary(**row) for row in rows]


@router.get("/conversations/{conversation_id}")
async def conversation(conversation_id: UUID, user: Student, request: Request) -> list[SavedMessage]:
    """One conversation's messages, oldest first. The referral is built from
    the office's current row, so contact details are never out of date."""
    async with request.app.state.db.connection() as connection:
        owned = await (
            await connection.execute(
                "select 1 from public.conversations where id = %s and user_id = %s",
                (conversation_id, user.id),
            )
        ).fetchone()
        if owned is None:
            raise HTTPException(404, "Conversation not found")
        rows = await (
            await connection.execute(
                """select m.sender, m.content, m.path, m.headline, m.sources, m.followup, m.created_at,
                          o.id as office_id, o.name_en, o.name_ar, o.email, o.phone,
                          o.location_en, o.location_ar, o.helpdesk_url
                   from public.messages m
                   left join public.offices o on o.id = m.referral_office_id
                   where m.conversation_id = %s
                   order by m.created_at, m.id""",
                (conversation_id,),
            )
        ).fetchall()
    return [saved_message(row) for row in rows]


def saved_message(row: dict) -> SavedMessage:
    referral: Referral | None = None
    if row["office_id"] is not None:
        referral = to_referral(row, "ar" if ARABIC.search(row["content"]) else "en")
    return SavedMessage(
        sender=row["sender"],
        content=row["content"],
        path=row["path"],
        headline=row["headline"],
        sources=row["sources"],
        followup=row["followup"],
        referral=referral,
        created_at=row["created_at"],
    )
