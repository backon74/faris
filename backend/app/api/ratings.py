"""POST /ratings (design contract, Section 5). Anyone may rate an answer
through the log_id of its final event; a second rating replaces the first."""

from fastapi import APIRouter, HTTPException, Request, Response

from app.models.api import RatingRequest

router = APIRouter(tags=["ratings"])


@router.post("/ratings", status_code=204, response_class=Response)
async def rate(body: RatingRequest, request: Request) -> Response:
    async with request.app.state.db.connection() as connection:
        row = await (
            await connection.execute(
                "update public.query_logs set rating = %s where id = %s returning id",
                (body.rating, body.log_id),
            )
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Answer not found")
    return Response(status_code=204)
