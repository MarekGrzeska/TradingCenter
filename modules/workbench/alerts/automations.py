"""The automations package as this package reaches it: its application in this process, through a client the assembly
gives. Two calls: what automations exist and what they take, on a save; and a run for a fire, on delivery."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

ABSENT = "the automations package is not part of this process"


class AutomationsUnreachable(Exception):
    """The package did not answer at all, or answered with something other than yes or no."""


@dataclass(frozen=True)
class Shape:
    """What a rule is checked against: the input fields an automation takes, and those it cannot run without."""

    name: str
    enabled: bool
    fields: tuple[str, ...]
    required: tuple[str, ...]


@dataclass(frozen=True)
class Start:
    """What became of asking for a run: `run_id` when it was queued (or had been, for this fire), else the refusal."""

    run_id: int | None = None
    refusal: str | None = None


class Automations:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def shapes(self) -> dict[str, Shape]:
        try:
            response = await self._client.get("/automations")
        except httpx.RequestError as err:
            raise AutomationsUnreachable(f"the automations package did not answer: {err}") from err
        if response.is_error:
            raise AutomationsUnreachable(f"the automations package answered {response.status_code}")
        found: dict[str, Shape] = {}
        for one in response.json().get("automations", []):
            inputs = one.get("inputs") or []
            found[one["name"]] = Shape(
                name=one["name"],
                enabled=bool(one.get("enabled")),
                fields=tuple(field["name"] for field in inputs),
                required=tuple(field["name"] for field in inputs if field.get("required") and field.get("default") is None),
            )
        return found

    async def start(self, automation: str, given: dict[str, Any], *, fire_id: int) -> Start:
        """One fire, one run: the key is the fire's, so asking again after a lost answer gets the same run."""
        body = {"automation": automation, "input": given, "source_key": f"alerts:fire:{fire_id}"}
        try:
            response = await self._client.post("/runs", json=body)
        except httpx.RequestError as err:
            raise AutomationsUnreachable(f"the automations package did not answer: {err}") from err
        if response.status_code in (200, 201):
            return Start(run_id=int(response.json()["id"]))
        if response.status_code == 422:
            return Start(refusal=_refusal(response))
        raise AutomationsUnreachable(f"the automations package answered {response.status_code}: {_refusal(response)}")


def _refusal(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text.strip() or response.reason_phrase
    if not isinstance(body, dict):
        return str(body)
    reasons = body.get("reasons") or []
    if reasons:
        return "; ".join(str(reason) for reason in reasons)
    return str(body.get("detail") or body)
