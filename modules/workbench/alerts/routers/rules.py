"""The rules as the operator writes them on a screen. The same writes an agent makes through a tool (`writing.py`); only
the author differs, and these routes admit nobody but the operator's applications."""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from fastapi import APIRouter, Request, Response, status

from .. import known, rules, store, writing
from ..contract import CheckOut, FireOut, HistoryOut, Problem, RuleIn, RuleOut, RulePatch
from . import deps

router = APIRouter(tags=["rules"])

HISTORY_ROWS = 30

_REFUSED: dict[int | str, dict[str, Any]] = {404: {"model": Problem}, 422: {"model": Problem}, 503: {"model": Problem}}


@router.get("/rules", response_model=list[RuleOut])
async def list_rules(request: Request) -> list[RuleOut]:
    """Every rule with what is wrong with it now. The recipients are asked once for the whole list, and a door that does
    not answer leaves the list drawn and unchecked rather than empty."""
    state = request.app.state
    recipients = await known.recipients_if_possible(state)
    async with deps.connection(state.pool) as conn:
        found = await store.list_rules(conn)
    return [rules.out(row, recipients=recipients) for row in found]


@router.post("/rules", response_model=RuleOut, status_code=status.HTTP_201_CREATED, responses=_REFUSED)
async def create(request: Request, body: RuleIn) -> RuleOut:
    return rules.written(await _as_operator(writing.create(request.app.state, body, by="operator")))


@router.put("/rules/{rule_id}", response_model=RuleOut, responses=_REFUSED)
async def replace(request: Request, rule_id: int, body: RuleIn) -> RuleOut:
    return rules.written(await _as_operator(writing.replace(request.app.state, rule_id, body, by="operator")))


@router.patch("/rules/{rule_id}", response_model=RuleOut, responses={404: {"model": Problem}})
async def switch(request: Request, rule_id: int, body: RulePatch) -> RuleOut:
    return rules.written(await _as_operator(writing.switch(request.app.state, rule_id, body.enabled, by="operator")))


@router.get("/rules/{rule_id}/history", response_model=HistoryOut, responses={404: {"model": Problem}})
async def history(request: Request, rule_id: int) -> HistoryOut:
    """What became of the rule lately — the first place to look when an alert did not come."""
    async with deps.connection(request.app.state.pool) as conn:
        if await store.get_rule(conn, rule_id) is None:
            raise deps.not_found(f"there is no rule {rule_id}")
        fired = await store.recent_fires(conn, rule_id, HISTORY_ROWS)
        looked = await store.recent_checks(conn, rule_id, HISTORY_ROWS)
    return HistoryOut(
        fires=[FireOut(
                at=row["created_at"],
                state=row["state"],
                reason=row["reason"],
                text=row["text"],
                push_state=row["push_state"],
                push_reason=row["push_reason"],
                automation_state=row["automation_state"],
                automation_run_id=row["automation_run_id"],
                automation_reason=row["automation_reason"],
            ) for row in fired],
        checks=[CheckOut(at=row["checked_at"], outcome=row["outcome"], reason=row["reason"]) for row in looked],
    )


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT, responses={404: {"model": Problem}})
async def delete(request: Request, rule_id: int) -> Response:
    """Removes the rule. Its fires stay in the archive (`GET /fires`) under the name it had; one not yet sent is let go."""
    await _as_operator(writing.delete(request.app.state, rule_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _as_operator[T](write: Awaitable[T]) -> T:
    try:
        return await write
    except writing.Refused as err:
        raise deps.refusal(err.code, err.detail, err.defects) from err
