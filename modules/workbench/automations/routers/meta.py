"""Liveness."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..contract import HealthOut

router = APIRouter()


@router.get("/", tags=["meta"])
async def root() -> dict:
    """What `deploy_probe.py` reads to tell this package from another one on the same plan."""
    return {"service": "automations", "docs": "/docs"}


@router.get("/health", tags=["meta"], response_model=HealthOut)
async def health(request: Request) -> HealthOut:
    """Whether the package can answer at all — its database. No count: a probe runs with nobody looking."""
    async with request.app.state.pool.acquire() as conn:
        await conn.fetchval("SELECT 1")
    return HealthOut(database="reachable")


@router.get("/ping", tags=["meta"])
async def ping() -> dict:
    """Proves only that the process is up and serving — nothing about its dependencies."""
    return {"status": "ok"}
