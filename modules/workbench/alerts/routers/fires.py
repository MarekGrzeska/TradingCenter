"""The archive of everything the rules told: every fire, newest first, and one whole. Read only — the role check at the
door keeps a `viewer` out, as from the rules."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request

from .. import store
from ..contract import FireDetailOut, FirePageOut, FireSummaryOut, Problem
from . import deps

router = APIRouter(tags=["fires"])

PAGE_LIMIT = 50


@router.get("/fires", response_model=FirePageOut)
async def page(
    request: Request,
    before: Annotated[int | None, Query(ge=1, description="the `next` of the previous page")] = None,
    limit: Annotated[int, Query(ge=1, le=PAGE_LIMIT)] = PAGE_LIMIT,
) -> FirePageOut:
    async with deps.connection(request.app.state.pool) as conn:
        rows = await store.fire_page(conn, before=before, limit=limit)
    items = [
        FireSummaryOut(
            id=row["id"],
            at=row["created_at"],
            rule_id=row["rule_id"],
            rule_name=row["rule_name"],
            excerpt=row["text"],
            state=row["state"],
            push_state=row["push_state"],
            automation_state=row["automation_state"],
        )
        for row in rows
    ]
    return FirePageOut(items=items, next=items[-1].id if len(items) == limit else None)


@router.get("/fires/{fire_id}", response_model=FireDetailOut, responses={404: {"model": Problem}})
async def one(request: Request, fire_id: int) -> FireDetailOut:
    async with deps.connection(request.app.state.pool) as conn:
        row = await store.get_fire(conn, fire_id)
    if row is None:
        raise deps.not_found(f"there is no fire {fire_id}")
    return FireDetailOut(
        id=row["id"],
        at=row["created_at"],
        rule_id=row["rule_id"],
        rule_name=row["rule_name"],
        state=row["state"],
        reason=row["reason"],
        text=row["text"],
        push_state=row["push_state"],
        push_reason=row["push_reason"],
        automation_state=row["automation_state"],
        automation_run_id=row["automation_run_id"],
        automation_reason=row["automation_reason"],
        target=row["target"],
    )
