"""POST /chat (design contract, Section 5). Server-Sent Events."""

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.models.api import ChatRequest
from app.pipeline.answer import Event, Pipeline
from app.services.auth import User, optional_user

router = APIRouter(tags=["chat"])


def sse(event: Event) -> str:
    name, data = event
    return f"event: {name}\ndata: {json.dumps(data.model_dump(mode='json'), ensure_ascii=False)}\n\n"


@router.post("/chat", response_class=StreamingResponse)
async def chat(
    body: ChatRequest, request: Request, user: Annotated[User | None, Depends(optional_user)]
) -> StreamingResponse:
    """Ask a question. Works for guests (no token). Events: state, meta,
    token (RAG only, one checked sentence each), final."""
    pipeline: Pipeline = request.app.state.pipeline
    conversation_id = None
    if user is not None and body.conversation_id is not None:
        async with request.app.state.db.connection() as connection:
            row = await (
                await connection.execute(
                    "select 1 from public.conversations where id = %s and user_id = %s",
                    (body.conversation_id, user.id),
                )
            ).fetchone()
        if row is None:
            raise HTTPException(404, "Conversation not found")
        conversation_id = body.conversation_id

    async def events() -> AsyncIterator[str]:
        async for event in pipeline.run(body, user, conversation_id):
            yield sse(event)

    return StreamingResponse(
        events(),
        media_type="text/event-stream; charset=utf-8",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
