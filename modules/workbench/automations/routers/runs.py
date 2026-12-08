"""Runs over REST: the terminal's history of what ran and why it ended so, the operator's cancel, and the package's
state — is the runner there, how much is waiting, how much of the day's ceiling is spent."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from tc_runtime.caller_access import IN_PROCESS_CALLER

from .. import runs
from ..contract import AlertRunIn, RunOut, RunsOut, RunStartedOut, StatusOut, run_detail, run_page
from .deps import BIGINT, REFUSALS, clock, not_found, pool, refused, require_operator_action

router = APIRouter(tags=["runs"])

RUN_ID = Path(ge=1, le=BIGINT)


@router.get("/runs", response_model=RunsOut)
async def list_runs(
    request: Request,
    automation: str | None = Query(default=None, max_length=64),
    before: int | None = Query(default=None, ge=1, le=BIGINT),
    limit: int = Query(default=50, ge=1, le=runs.MAX_PAGE),
) -> RunsOut:
    """Newest first; one automation's when it is named."""
    async with pool(request).acquire() as conn:
        rows = await runs.listing(conn, automation=automation, before=before, limit=limit)
    return run_page(rows, limit)


def only_the_process(request: Request) -> None:
    """A scope key no request can carry: a run started from the internet in a rule's name is a run nobody asked for."""
    if not request.scope.get(IN_PROCESS_CALLER):
        raise HTTPException(status_code=403, detail="this route is for the packages of this process, not for a caller")


@router.post(
    "/runs",
    response_model=RunStartedOut,
    status_code=201,
    responses=REFUSALS,
    dependencies=[Depends(only_the_process)],
)
async def start_for_alert(request: Request, body: AlertRunIn):
    """The alerts package's door: one fire, one run, however often the fire asks. Every refusal is final for that fire."""
    state = request.app.state
    async with pool(request).acquire() as conn:
        try:
            started = await runs.start(
                conn,
                body.automation,
                dict(body.input),
                source="alert",
                source_key=body.source_key,
                max_per_day=state.settings.max_runs_per_day,
                now=clock(state),
            )
        except runs.RunRefused as err:
            return refused(f"the automation {body.automation} was not run", err.reasons)
    return RunStartedOut(id=started.id, status=started.status, created=started.created)


@router.get("/runs/{run_id}", response_model=RunOut, responses=REFUSALS)
async def read_run(request: Request, run_id: int = RUN_ID) -> RunOut:
    async with pool(request).acquire() as conn:
        try:
            row, saved = await runs.read(conn, run_id)
        except runs.RunNotFound:
            raise not_found(f"the run {run_id}") from None
    return run_detail(row, saved)


@router.post(
    "/runs/{run_id}/cancel",
    response_model=RunOut,
    responses={**REFUSALS, 409: REFUSALS[422]},
    dependencies=[Depends(require_operator_action)],
)
async def cancel_run(request: Request, run_id: int = RUN_ID):
    """A waiting run never starts; a running one is marked cancelled, though its process on the agent is not stopped."""
    async with pool(request).acquire() as conn:
        try:
            await runs.cancel(conn, run_id, clock(request.app.state))
            row, saved = await runs.read(conn, run_id)
        except runs.RunNotFound:
            raise not_found(f"the run {run_id}") from None
        except runs.RunRefused as err:
            return refused(f"the run {run_id} was not cancelled", err.reasons, status=409)
    return run_detail(row, saved)


@router.get("/status", response_model=StatusOut)
async def read_status(request: Request) -> StatusOut:
    """On demand only — four counts over the waiting runs and today's, never on a timer."""
    state = request.app.state
    now = clock(state)
    async with pool(request).acquire() as conn:
        found = await runs.state(conn, now)
    return StatusOut(
        runner_connected=runs.runner_connected(found.last_claim_at, now, state.settings.runner_period_seconds),
        last_claim_at=found.last_claim_at,
        queued=found.queued,
        running=found.running,
        today=found.today,
        max_runs_per_day=state.settings.max_runs_per_day,
        alerts_connected=getattr(state, "alerts", None) is not None,
        candles_connected=getattr(state, "candles", None) is not None,
    )
