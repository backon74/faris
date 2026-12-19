import psycopg
from fastapi import APIRouter, HTTPException, Request
from psycopg_pool import PoolTimeout

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness."""
    return {"status": "ok"}


@router.get("/health/db")
async def health_db(request: Request) -> dict[str, str]:
    """The database answers. Called every 3 days so Supabase does not pause."""
    try:
        await request.app.state.db.ping()
    except (psycopg.Error, PoolTimeout, OSError):
        raise HTTPException(503, "The database is not reachable") from None
    return {"status": "ok"}
