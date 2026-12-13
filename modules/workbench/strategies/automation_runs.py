"""The automations package's word on a run, asked over its REST contract in this process: whether the run is still
running, whose it is, and whether its profile names a tool. The research tools act in a run's name only on that word
(`strategies-tools`); this package never reads the other's tables."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ValidationError

SURFACE = "mcp__tc-strategies__"


class RunNotGranted(Exception):
    """The run may not do this here; the message says why, for the model."""


@dataclass(frozen=True)
class Grant:
    run_id: int
    automation: str


class _Run(BaseModel):
    """The part of the automations package's `RunOut` read here."""

    id: int
    automation: str
    status: str
    tools: list[str] | None


class AutomationRuns:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def grant(self, run_id: int, tool: str) -> Grant:
        try:
            response = await self._client.get(f"/runs/{run_id}")
        except httpx.HTTPError as err:
            raise RunNotGranted(f"the automations package cannot be asked about run {run_id} now: {err}") from err
        if response.status_code == 404:
            raise RunNotGranted(f"there is no run {run_id}")
        if response.status_code != 200:
            raise RunNotGranted(f"the automations package answered {response.status_code} about run {run_id}")
        try:
            run = _Run.model_validate(response.json())
        except ValidationError as err:
            raise RunNotGranted(f"the automations package's answer about run {run_id} was not understood") from err
        return decide(run, tool)


def decide(run: _Run, tool: str) -> Grant:
    if run.status != "running":
        raise RunNotGranted(f"the run {run.id} is {run.status}; only a running run writes, and nothing was written")
    if SURFACE + tool not in (run.tools or []):
        raise RunNotGranted(f"the run {run.id}'s automation was not given {SURFACE + tool}; nothing was written")
    return Grant(run_id=run.id, automation=run.automation)
