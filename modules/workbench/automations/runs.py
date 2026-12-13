"""Runs: one execution of an automation, from the request to its end (`automations-runs`).

    queued → running → completed | failed | cancelled
    queued → cancelled | expired

A run is claimed at most once — the statement that reads it marks it `running` — and an ended run never changes again.
A run lost between the workbench and the runner ends `failed: lost` and is never retried: its skill clears its drawings
before it draws, and a second pass halfway through the first would be worse than none.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

import asyncpg

from . import automations, questions, skills

Status = Literal["queued", "running", "completed", "failed", "cancelled", "expired"]
Source = Literal["operator", "schedule", "alert"]
WARSAW = ZoneInfo("Europe/Warsaw")
MAX_PAGE = 100
MAX_SUMMARY = 4000
MAX_REASON = 500

TRANSITIONS: dict[str, frozenset[str]] = {
    "queued": frozenset({"running", "cancelled", "expired"}),
    "running": frozenset({"completed", "failed", "cancelled"}),
}
ENDED = frozenset({"completed", "failed", "cancelled", "expired"})

# Taken for the length of a transaction that creates a run, so two requests cannot both take the day's last place.
CREATE_LOCK = 8141


def may_move(current: str, to: str) -> bool:
    return to in TRANSITIONS.get(current, frozenset())


def day_start(now: datetime) -> datetime:
    """Midnight in Warsaw of the day `now` is in — where the daily ceiling counts from."""
    local = now.astimezone(WARSAW)
    return datetime.combine(local.date(), time(0), tzinfo=WARSAW)


class RunRefused(ValueError):
    """`code` says which kind, for a caller that reports it on its own record (an alert's fire): `missing`, `disabled`,
    `input`, `ceiling`, `ended`."""

    def __init__(self, code: str, reasons: list[str]) -> None:
        super().__init__("; ".join(reasons))
        self.code = code
        self.reasons = reasons


class RunNotFound(LookupError):
    pass


@dataclass(frozen=True)
class Started:
    id: int
    status: str
    created: bool


def operator_key() -> str:
    """A run asked for by hand is its own: two presses are two runs."""
    return f"operator:{uuid.uuid4()}"


async def start(
    conn: asyncpg.Connection,
    automation: str,
    given: dict[str, Any],
    *,
    source: Source,
    source_key: str,
    max_per_day: int,
    now: datetime,
) -> Started:
    """A queued run of `automation`, or the run `source_key` already made."""
    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock($1)", CREATE_LOCK)
        existing = await conn.fetchrow("SELECT id, status FROM runs WHERE source_key = $1", source_key)
        if existing is not None:
            return Started(id=existing["id"], status=existing["status"], created=False)
        try:
            found = await automations.read(conn, automation)
        except automations.AutomationNotFound:
            raise RunRefused("missing", [f"there is no automation {automation}"]) from None
        if not found.enabled:
            raise RunRefused("disabled", [f"the automation {automation} is disabled"])
        resolved, reasons = automations.resolve_input(found.inputs, given)
        if reasons:
            raise RunRefused("input", reasons)
        today = await conn.fetchval("SELECT count(*) FROM runs WHERE queued_at >= $1", day_start(now))
        if (today or 0) >= max_per_day:
            raise RunRefused(
                "ceiling", [f"the daily ceiling of {max_per_day} runs is reached; it resets at midnight in Warsaw"]
            )
        run_id = await conn.fetchval(
            """
            INSERT INTO runs (automation_id, automation_name, input, source, source_key, queued_at)
            VALUES ($1, $2, $3::jsonb, $4, $5, $6) RETURNING id
            """,
            found.id,
            found.name,
            json.dumps(resolved),
            source,
            source_key,
            now,
        )
    return Started(id=int(run_id), status="queued", created=True)  # pyright: ignore[reportArgumentType]


@dataclass(frozen=True)
class Claimed:
    """Everything a run needs to execute, so the runner asks nothing else."""

    id: int
    automation: str
    input: dict[str, Any]
    tools: list[str]
    timeout_minutes: int
    skill: skills.Revision
    max_turns: int


async def claim(conn: asyncpg.Connection, now: datetime) -> Claimed | None:
    """The oldest waiting run, marked `running` by the statement that picks it; none when nothing waits. A run past its
    automation's delay is left to the sweep, which expires it."""
    async with conn.transaction():
        await conn.execute(
            "INSERT INTO runner_state (id, last_claim_at) VALUES (1, $1) "
            "ON CONFLICT (id) DO UPDATE SET last_claim_at = EXCLUDED.last_claim_at",
            now,
        )
        row = await conn.fetchrow(
            """
            WITH next AS (
                SELECT r.id FROM runs r JOIN automations a ON a.id = r.automation_id
                WHERE r.status = 'queued' AND r.queued_at > $1::timestamptz - make_interval(mins => a.max_delay_minutes)
                ORDER BY r.id LIMIT 1
                FOR UPDATE OF r SKIP LOCKED
            )
            UPDATE runs r SET status = 'running', started_at = $1, skill_name = a.skill_name, tools = a.tools,
                   max_turns = a.max_turns,
                   skill_revision = (SELECT max(v.n) FROM skill_revisions v JOIN skills s ON s.id = v.skill_id
                                     WHERE s.name = a.skill_name)
            FROM next, automations a
            WHERE r.id = next.id AND a.id = r.automation_id
            RETURNING r.id, r.automation_name, r.input, r.tools, a.timeout_minutes, r.skill_name, r.skill_revision,
                      r.max_turns
            """,
            now,
        )
        if row is None:
            return None
        revision = await skills.read(conn, row["skill_name"], row["skill_revision"])
    raw = row["input"]
    return Claimed(
        id=row["id"],
        automation=row["automation_name"],
        input=json.loads(raw) if isinstance(raw, str) else dict(raw),
        tools=list(row["tools"]),
        timeout_minutes=row["timeout_minutes"],
        skill=revision,
        max_turns=row["max_turns"],
    )


async def finish(
    conn: asyncpg.Connection,
    run_id: int,
    status: Literal["completed", "failed"],
    *,
    reason: str | None,
    summary: str | None,
    result: dict[str, Any] | None,
    now: datetime,
) -> None:
    """The end the runner reports. Only a running run ends this way; any other is refused and stays as it was. What the
    run took of the operator's answers is delivered when it completed and let go otherwise."""
    async with conn.transaction():
        ended = await _finish(conn, run_id, status, reason=reason, summary=summary, result=result, now=now)
        if ended is not None:
            await questions.settle(conn, run_id, completed=status == "completed")
    if ended is None:
        current = await conn.fetchval("SELECT status FROM runs WHERE id = $1", run_id)
        if current is None:
            raise RunNotFound(str(run_id))
        raise RunRefused("ended", [f"the run {run_id} is {current}; only a running run can be finished"])


async def _finish(
    conn: asyncpg.Connection,
    run_id: int,
    status: str,
    *,
    reason: str | None,
    summary: str | None,
    result: dict[str, Any] | None,
    now: datetime,
) -> int | None:
    return await conn.fetchval(
        """
        UPDATE runs SET status = $2, reason = $3, summary = $4, result = $5::jsonb, finished_at = $6
        WHERE id = $1 AND status = 'running' RETURNING id
        """,
        run_id,
        status,
        None if reason is None else reason[:MAX_REASON],
        None if summary is None else summary[:MAX_SUMMARY],
        None if result is None else json.dumps(result),
        now,
    )


async def cancel(conn: asyncpg.Connection, run_id: int, now: datetime) -> str:
    """Cancelled, and what it was: a running run is marked so, but the runner's process is not stopped from here."""
    async with conn.transaction():
        row = await _cancel(conn, run_id, now)
        if row is not None:
            await questions.settle(conn, run_id, completed=False)
    if row is not None:
        return row["status"]
    current = await conn.fetchval("SELECT status FROM runs WHERE id = $1", run_id)
    if current is None:
        raise RunNotFound(str(run_id))
    raise RunRefused("ended", [f"the run {run_id} is already {current}"])


async def _cancel(conn: asyncpg.Connection, run_id: int, now: datetime) -> asyncpg.Record | None:
    return await conn.fetchrow(
        """
        UPDATE runs r SET status = 'cancelled', reason = 'cancelled by the operator', finished_at = $2
        FROM runs prior WHERE r.id = $1 AND prior.id = r.id AND r.status IN ('queued', 'running')
        RETURNING prior.status
        """,
        run_id,
        now,
    )


async def sweep(conn: asyncpg.Connection, now: datetime, *, grace_minutes: int) -> tuple[int, int]:
    """Ends what will never end by itself: a run waiting past its automation's delay expires, a run running past its
    limit and the grace is lost. How many of each. Reads the waiting runs only (`runs_waiting`)."""
    expired = await conn.fetch(
        """
        UPDATE runs r SET status = 'expired', finished_at = $1,
               reason = 'waited longer than ' || COALESCE(a.max_delay_minutes, 0) || ' minutes for the runner'
        FROM runs w LEFT JOIN automations a ON a.id = w.automation_id
        WHERE r.id = w.id AND w.status = 'queued'
          AND (a.id IS NULL OR w.queued_at <= $1::timestamptz - make_interval(mins => a.max_delay_minutes))
        RETURNING r.id
        """,
        now,
    )
    lost = await conn.fetch(
        """
        UPDATE runs r SET status = 'failed', finished_at = $1, reason = 'lost'
        FROM runs w LEFT JOIN automations a ON a.id = w.automation_id
        WHERE r.id = w.id AND w.status = 'running'
          AND w.started_at <= $1::timestamptz - make_interval(mins => COALESCE(a.timeout_minutes, 0) + $2)
        RETURNING r.id
        """,
        now,
        grace_minutes,
    )
    for row in lost:
        await questions.settle(conn, row["id"], completed=False)
    return len(expired), len(lost)


_RUN = """
    r.id, r.automation_name, r.input, r.source, r.source_key, r.status, r.reason, r.skill_name, r.skill_revision,
    r.summary, r.result, r.queued_at, r.started_at, r.finished_at, r.tools
"""


async def listing(
    conn: asyncpg.Connection, *, automation: str | None = None, before: int | None = None, limit: int = 50
) -> list[asyncpg.Record]:
    """Newest first, a page at a time; `before` is the last id already read."""
    page = max(1, min(limit, MAX_PAGE))
    after = before if before is not None else 2**63 - 1
    if automation is None:
        return await conn.fetch(f"SELECT {_RUN} FROM runs r WHERE r.id < $1 ORDER BY r.id DESC LIMIT $2", after, page)
    return await conn.fetch(
        f"SELECT {_RUN} FROM runs r WHERE r.automation_name = $1 AND r.id < $2 ORDER BY r.id DESC LIMIT $3",
        automation,
        after,
        page,
    )


async def read(conn: asyncpg.Connection, run_id: int) -> tuple[asyncpg.Record, list[asyncpg.Record]]:
    """The run and the artifacts it saved (id and title)."""
    row = await conn.fetchrow(f"SELECT {_RUN} FROM runs r WHERE r.id = $1", run_id)
    if row is None:
        raise RunNotFound(str(run_id))
    saved = await conn.fetch("SELECT id, title FROM artifacts WHERE run_id = $1 ORDER BY id", run_id)
    return row, saved


@dataclass(frozen=True)
class State:
    last_claim_at: datetime | None
    queued: int
    running: int
    today: int


async def state(conn: asyncpg.Connection, now: datetime) -> State:
    row = await conn.fetchrow(
        """
        SELECT (SELECT last_claim_at FROM runner_state WHERE id = 1) AS last_claim_at,
               (SELECT count(*) FROM runs WHERE status = 'queued') AS queued,
               (SELECT count(*) FROM runs WHERE status = 'running') AS running,
               (SELECT count(*) FROM runs WHERE queued_at >= $1) AS today
        """,
        day_start(now),
    )
    assert row is not None
    return State(last_claim_at=row["last_claim_at"], queued=row["queued"], running=row["running"], today=row["today"])


def runner_connected(last_claim_at: datetime | None, now: datetime, period_seconds: float) -> bool:
    """Seen within three of its periods."""
    return last_claim_at is not None and now - last_claim_at <= timedelta(seconds=3 * period_seconds)
