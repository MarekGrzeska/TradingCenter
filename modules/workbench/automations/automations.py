"""Automations: a skill, the input it is run with, when it runs, the tools a run is given and how long it may take.
Not the skill's text and not a revision: a run takes the newest revision when it is claimed (`automations-catalogue`)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

import asyncpg

from . import questions
from .catalogue import mixed, outside

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FIELD = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
CLOCK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
FieldType = Literal["string", "number", "integer", "boolean"]
MAX_DESCRIPTION = 2000
MAX_FIELDS = 20
MAX_TIMES = 24
MAX_TIMEOUT_MINUTES = 120
MAX_DELAY_MINUTES = 24 * 60
MAX_TOOLS = 60
MAX_TURNS = 400
DEFAULT_TURNS = 80


class AutomationRefused(ValueError):
    def __init__(self, reasons: list[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


class AutomationNotFound(LookupError):
    pass


@dataclass(frozen=True)
class InputField:
    name: str
    type: FieldType = "string"
    description: str = ""
    required: bool = False
    default: Any = None


@dataclass(frozen=True)
class Schedule:
    """Times of day in Europe/Warsaw, on ISO weekdays (1 Monday … 7 Sunday)."""

    times: list[str]
    days: list[int] = field(default_factory=lambda: [1, 2, 3, 4, 5, 6, 7])


@dataclass(frozen=True)
class AutomationDraft:
    name: str
    skill: str
    description: str = ""
    inputs: list[InputField] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    timeout_minutes: int = 20
    max_delay_minutes: int = 120
    schedule: Schedule | None = None
    enabled: bool = True
    max_turns: int = DEFAULT_TURNS


_PYTHON: dict[str, tuple[type, ...]] = {"string": (str,), "number": (int, float), "integer": (int,), "boolean": (bool,)}


def _fits(kind: str, value: Any) -> bool:
    # bool is an int to Python; a true/false where a number is asked is still the wrong answer.
    if kind != "boolean" and isinstance(value, bool):
        return False
    return isinstance(value, _PYTHON[kind])


def check(draft: AutomationDraft) -> list[str]:
    """Every reason `draft` cannot be saved, each naming its field; empty when it can. The skill's existence is the
    database's to answer, in `save`."""
    reasons: list[str] = []
    if not NAME.match(draft.name):
        reasons.append(f"name: {draft.name!r} must be lower-case letters, digits and hyphens, at most 64")
    if not NAME.match(draft.skill):
        reasons.append(f"skill: {draft.skill!r} is not a skill's name")
    if len(draft.description) > MAX_DESCRIPTION:
        reasons.append(f"description: at most {MAX_DESCRIPTION} characters")
    if len(draft.tools) > MAX_TOOLS:
        reasons.append(f"tools: at most {MAX_TOOLS}")
    for tool in outside(draft.tools):
        reasons.append(f"tools: {tool} is not one a run may be given")
    if collision := mixed(draft.tools):
        reasons.append(f"tools: {', '.join(collision)} — a run that writes strategies reads nothing strangers wrote")
    if not 1 <= draft.max_turns <= MAX_TURNS:
        reasons.append(f"max_turns: between 1 and {MAX_TURNS}")
    if not 1 <= draft.timeout_minutes <= MAX_TIMEOUT_MINUTES:
        reasons.append(f"timeout_minutes: between 1 and {MAX_TIMEOUT_MINUTES}")
    if not 1 <= draft.max_delay_minutes <= MAX_DELAY_MINUTES:
        reasons.append(f"max_delay_minutes: between 1 and {MAX_DELAY_MINUTES}")
    if len(draft.inputs) > MAX_FIELDS:
        reasons.append(f"inputs: at most {MAX_FIELDS} fields")
    seen: set[str] = set()
    for item in draft.inputs:
        if not FIELD.match(item.name):
            reasons.append(f"inputs: {item.name!r} must be a lower-case identifier")
        elif item.name in seen:
            reasons.append(f"inputs: {item.name} is named twice")
        seen.add(item.name)
        if item.type not in _PYTHON:
            reasons.append(f"inputs.{item.name}: type must be string, number, integer or boolean")
        elif item.default is not None and not _fits(item.type, item.default):
            reasons.append(f"inputs.{item.name}: the default is not of type {item.type}")
    if draft.schedule is not None:
        times, days = draft.schedule.times, draft.schedule.days
        if not times or len(times) > MAX_TIMES:
            reasons.append(f"schedule.times: between 1 and {MAX_TIMES} times of day")
        reasons += [f"schedule.times: {t!r} is not HH:MM" for t in times if not CLOCK.match(t)]
        if not days or any(d not in range(1, 8) for d in days):
            reasons.append("schedule.days: ISO weekdays, 1 (Monday) to 7 (Sunday), at least one")
    return reasons


def resolve_input(inputs: list[InputField], given: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The input a run gets — defaults filled in — and every reason `given` does not fit, naming the field."""
    known = {item.name: item for item in inputs}
    reasons = [f"input.{name}: the automation has no such field" for name in given if name not in known]
    resolved: dict[str, Any] = {}
    for item in inputs:
        value = given.get(item.name, item.default)
        if value is None:
            if item.required:
                reasons.append(f"input.{item.name}: required")
            continue
        if not _fits(item.type, value):
            reasons.append(f"input.{item.name}: must be of type {item.type}")
            continue
        resolved[item.name] = value
    return resolved, reasons


@dataclass(frozen=True)
class Automation:
    id: int
    name: str
    skill: str
    description: str
    inputs: list[InputField]
    tools: list[str]
    timeout_minutes: int
    max_delay_minutes: int
    schedule: Schedule | None
    enabled: bool
    updated_at: datetime
    max_turns: int = DEFAULT_TURNS


def _json(raw: Any) -> Any:
    return json.loads(raw) if isinstance(raw, str) else raw


def from_row(row: asyncpg.Record) -> Automation:
    schema = _json(row["input_schema"]) or {}
    schedule = _json(row["schedule"])
    return Automation(
        id=row["id"],
        name=row["name"],
        skill=row["skill_name"],
        description=row["description"],
        inputs=[InputField(**item) for item in schema.get("fields", [])],
        tools=list(row["tools"]),
        timeout_minutes=row["timeout_minutes"],
        max_delay_minutes=row["max_delay_minutes"],
        schedule=None if schedule is None else Schedule(times=schedule["times"], days=schedule["days"]),
        enabled=row["enabled"],
        updated_at=row["updated_at"],
        max_turns=row["max_turns"],
    )


COLUMNS = (
    "id, name, skill_name, description, input_schema, tools, timeout_minutes, max_delay_minutes, schedule, enabled, "
    "updated_at, max_turns"
)


Expect = datetime | Literal["new"] | None


async def _expected(conn: asyncpg.Connection, name: str, expect: Expect) -> None:
    """`new`: no automation by this name yet. A time: the automation as last read, unchanged since — so a write never lands
    on one the caller has not seen. Read under a lock on the row, which the write then holds until it commits."""
    if expect is None:
        return
    current = await conn.fetchval("SELECT updated_at FROM automations WHERE name = $1 FOR UPDATE", name)
    if expect == "new":
        if current is not None:
            raise AutomationRefused([f"name: an automation {name} already exists; read it and update it instead"])
        return
    if current is None:
        raise AutomationRefused([f"name: there is no automation {name}"])
    if current != expect:
        raise AutomationRefused(
            [f"updated_at: {name} changed at {current.isoformat()}, after the version you read; read it again first"]
        )


async def save(conn: asyncpg.Connection, draft: AutomationDraft, *, expect: Expect = None) -> tuple[Automation, bool]:
    """Created or replaced whole, by name; whether it was created. `expect` makes it create only, or replace only the
    version the caller read."""
    reasons = check(draft)
    if reasons:
        raise AutomationRefused(reasons)
    async with conn.transaction():
        await _expected(conn, draft.name, expect)
        if await conn.fetchval("SELECT 1 FROM skills WHERE name = $1", draft.skill) is None:
            raise AutomationRefused([f"skill: there is no skill {draft.skill}; save it first"])
        schema = json.dumps({"fields": [item.__dict__ for item in draft.inputs]})
        defaults = json.dumps({i.name: i.default for i in draft.inputs if i.default is not None})
        schedule = None if draft.schedule is None else json.dumps(draft.schedule.__dict__)
        row = await conn.fetchrow(
            f"""
            INSERT INTO automations (name, skill_name, description, input_schema, input_defaults, tools,
                                     timeout_minutes, max_delay_minutes, schedule, enabled, max_turns)
            VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6, $7, $8, $9::jsonb, $10, $11)
            ON CONFLICT (name) DO UPDATE SET
                skill_name = EXCLUDED.skill_name, description = EXCLUDED.description,
                input_schema = EXCLUDED.input_schema, input_defaults = EXCLUDED.input_defaults, tools = EXCLUDED.tools,
                timeout_minutes = EXCLUDED.timeout_minutes, max_delay_minutes = EXCLUDED.max_delay_minutes,
                schedule = EXCLUDED.schedule, enabled = EXCLUDED.enabled, max_turns = EXCLUDED.max_turns,
                updated_at = now()
            RETURNING {COLUMNS}, (xmax = 0) AS created
            """,
            draft.name,
            draft.skill,
            draft.description,
            schema,
            defaults,
            draft.tools,
            draft.timeout_minutes,
            draft.max_delay_minutes,
            schedule,
            draft.enabled,
            draft.max_turns,
        )
    assert row is not None
    return from_row(row), bool(row["created"])


async def listing(conn: asyncpg.Connection) -> list[tuple[Automation, asyncpg.Record | None]]:
    """Every automation by name, each with its newest run — the screen's list."""
    found = [from_row(row) for row in await conn.fetch(f"SELECT {COLUMNS} FROM automations ORDER BY name")]
    latest = {
        row["automation_id"]: row
        for row in await conn.fetch(
            """
            SELECT r.* FROM unnest($1::bigint[]) AS a(id)
            CROSS JOIN LATERAL (
                SELECT automation_id, id, automation_name, source, status, reason, summary, skill_name, skill_revision,
                       queued_at, started_at, finished_at
                FROM runs WHERE automation_id = a.id ORDER BY id DESC LIMIT 1
            ) r
            """,
            [a.id for a in found],
        )
    }
    return [(a, latest.get(a.id)) for a in found]


async def read(conn: asyncpg.Connection, name: str) -> Automation:
    row = await conn.fetchrow(f"SELECT {COLUMNS} FROM automations WHERE name = $1", name)
    if row is None:
        raise AutomationNotFound(name)
    return from_row(row)


async def delete(conn: asyncpg.Connection, name: str, *, expect: datetime | None = None) -> None:
    """Gone; its runs and questions stay, by name, the runs still waiting are cancelled with it so nothing claims them,
    and its open questions are withdrawn. `expect`: only the version the caller read."""
    async with conn.transaction():
        if expect is not None:
            if await conn.fetchval("SELECT 1 FROM automations WHERE name = $1", name) is None:
                raise AutomationNotFound(name)
            await _expected(conn, name, expect)
        found = await conn.fetchval("DELETE FROM automations WHERE name = $1 RETURNING id", name)
        if found is None:
            raise AutomationNotFound(name)
        await conn.execute(
            "UPDATE runs SET status = 'cancelled', reason = 'the automation was deleted', finished_at = now() "
            "WHERE automation_name = $1 AND status = 'queued'",
            name,
        )
        await questions.withdraw(conn, name)
