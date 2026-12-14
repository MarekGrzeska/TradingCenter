"""Automations over REST: the terminal's list, form and "run now", and the catalogue the form is built from."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Request, Response

from .. import automations, questions, runs, skills
from ..contract import (
    AutomationIn,
    AutomationOut,
    AutomationSavedOut,
    AutomationsOut,
    CatalogOut,
    RunIn,
    RunStartedOut,
    automation_draft,
    automation_out,
    catalog,
)
from .deps import REFUSALS, clock, not_found, pool, refused, require_operator_action, require_writer

router = APIRouter(tags=["automations"])

NAME = Path(min_length=1, max_length=64)


@router.get("/catalog", response_model=CatalogOut)
async def read_catalog(request: Request) -> CatalogOut:
    """What an automation can be made of: the skills, the tools a run may be given, the artifact styles."""
    async with pool(request).acquire() as conn:
        return catalog([row["name"] for row in await skills.listing(conn)])


@router.get("/automations", response_model=AutomationsOut)
async def list_automations(request: Request) -> AutomationsOut:
    """Each with its newest run and how many of its questions wait for the operator."""
    state = request.app.state
    async with pool(request).acquire() as conn:
        found = await automations.listing(conn)
        counts = await questions.open_counts(conn, now=clock(state), valid_days=state.settings.question_valid_days)
    return AutomationsOut(automations=[automation_out(a, last, counts.get(a.name, 0)) for a, last in found])


@router.get("/automations/{name}", response_model=AutomationOut, responses=REFUSALS)
async def read_automation(request: Request, name: str = NAME) -> AutomationOut:
    state = request.app.state
    async with pool(request).acquire() as conn:
        try:
            found = await automations.read(conn, name)
        except automations.AutomationNotFound:
            raise not_found(f"the automation {name}") from None
        counts = await questions.open_counts(
            conn, now=clock(state), valid_days=state.settings.question_valid_days, automation=name
        )
    return automation_out(found, None, counts.get(name, 0))


@router.put(
    "/automations/{name}",
    response_model=AutomationSavedOut,
    responses=REFUSALS,
    dependencies=[Depends(require_writer)],
)
async def save_automation(request: Request, body: AutomationIn, name: str = NAME):
    """Created or replaced whole. Every reason it is refused names its field."""
    async with pool(request).acquire() as conn:
        try:
            _, created = await automations.save(conn, automation_draft(name, body))
        except automations.AutomationRefused as err:
            return refused(f"the automation {name} was not saved", err.reasons)
    return AutomationSavedOut(name=name, created=created)


@router.delete("/automations/{name}", status_code=204, responses=REFUSALS, dependencies=[Depends(require_writer)])
async def delete_automation(request: Request, name: str = NAME):
    """Gone; its runs stay, and those still waiting are cancelled."""
    async with pool(request).acquire() as conn:
        try:
            await automations.delete(conn, name)
        except automations.AutomationNotFound:
            raise not_found(f"the automation {name}") from None
    return Response(status_code=204)


@router.post(
    "/automations/{name}/runs",
    response_model=RunStartedOut,
    status_code=201,
    responses=REFUSALS,
    dependencies=[Depends(require_operator_action)],
)
async def run_automation(request: Request, body: RunIn, name: str = NAME):
    """"Run now": a queued run by the operator, under the same daily ceiling as every other."""
    state = request.app.state
    async with pool(request).acquire() as conn:
        try:
            started = await runs.start(
                conn,
                name,
                dict(body.input),
                source="operator",
                source_key=runs.operator_key(),
                max_per_day=state.settings.max_runs_per_day,
                now=clock(state),
            )
        except runs.RunRefused as err:
            if err.code == "missing":
                raise not_found(f"the automation {name}") from None
            return refused(f"the automation {name} was not run", err.reasons)
    return RunStartedOut(id=started.id, status=started.status, created=started.created)
