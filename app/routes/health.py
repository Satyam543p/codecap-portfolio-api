from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlmodel.ext.asyncio.session import AsyncSession

from ..db import get_session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """In-memory liveness check for UptimeRobot (zero DB touch)."""
    return {"status": "ok"}


@router.get("/healthz")
async def healthz_check() -> dict[str, str]:
    """Render health check endpoint."""
    return {"status": "ok"}


@router.get("/health/db")
async def health_db_check(
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    """Lightweight SELECT 1 to prevent Supabase free-tier auto-pause."""
    try:
        await session.exec(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unreachable: {exc}",
        ) from exc
    return {"status": "ok", "database": "reachable"}
