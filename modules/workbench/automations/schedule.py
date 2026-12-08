"""The package's clock: scheduled times become runs, each at most once, and runs that will never end by themselves are
ended (`automations-catalogue`, `automations-runs`).

A time missed while the process was down is made up within an hour and otherwise recorded as skipped. The row in
`schedule_slots` is the gate: whoever inserts it handles the time, so two ticks in one minute give one run.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

import asyncpg

from . import automations, runs
from .runs import WARSAW

log = logging.getLogger(__name__)

CATCH_UP = timedelta(minutes=60)
# How far back the clock looks for a time it never handled; older ones are nobody's business any more.
LOOK_BACK = timedelta(hours=24)


def slots_between(schedule: automations.Schedule, start: datetime, end: datetime) -> list[datetime]:
    """Every scheduled time in (start, end], as aware instants. A time that does not exist on a day (the hour the clocks
    go forward) is taken as the same wall time after the change, as zoneinfo resolves it."""
    found: list[datetime] = []
    day: date = start.astimezone(WARSAW).date()
    last: date = end.astimezone(WARSAW).date()
    while day <= last:
        if day.isoweekday() in schedule.days:
            for clock in schedule.times:
                hour, minute = (int(part) for part in clock.split(":"))
                slot = datetime.combine(day, time(hour, minute), tzinfo=WARSAW)
                if start < slot <= end:
                    found.append(slot)
        day += timedelta(days=1)
    return sorted(found)


def outcome(slot: datetime, now: datetime) -> str:
    """`start` while the time is less than an hour old, `skip` after."""
    return "start" if now - slot <= CATCH_UP else "skip"


@dataclass(frozen=True)
class Tick:
    started: int = 0
    skipped: int = 0
    refused: int = 0
    expired: int = 0
    lost: int = 0


async def tick(conn: asyncpg.Connection, now: datetime, *, max_per_day: int, grace_minutes: int) -> Tick:
    """One turn of the clock: the schedules, then the sweep."""
    started = skipped = refused = 0
    scheduled = await conn.fetch(
        f"SELECT {automations.COLUMNS} FROM automations WHERE enabled AND schedule IS NOT NULL ORDER BY id"
    )
    for row in scheduled:
        automation = automations.from_row(row)
        assert automation.schedule is not None
        # A time before the automation was last saved belongs to the schedule it had then.
        since = max(now - LOOK_BACK, automation.updated_at)
        handled = {
            r["slot"]
            for r in await conn.fetch(
                "SELECT slot FROM schedule_slots WHERE automation_id = $1 AND slot > $2", automation.id, since
            )
        }
        for slot in slots_between(automation.schedule, since, now):
            if slot in handled:
                continue
            if outcome(slot, now) == "skip":
                inserted = await conn.fetchval(
                    "INSERT INTO schedule_slots (automation_id, slot, outcome, reason) VALUES ($1, $2, 'skipped', $3) "
                    "ON CONFLICT DO NOTHING RETURNING slot",
                    automation.id,
                    slot,
                    "the workbench was not running at that time, nor within the hour after",
                )
                skipped += inserted is not None
                continue
            async with conn.transaction():
                inserted = await conn.fetchval(
                    "INSERT INTO schedule_slots (automation_id, slot, outcome) VALUES ($1, $2, 'started') "
                    "ON CONFLICT DO NOTHING RETURNING slot",
                    automation.id,
                    slot,
                )
                if inserted is None:
                    continue
                key = f"schedule:{automation.id}:{slot.astimezone(WARSAW).strftime('%Y-%m-%d %H:%M')}"
                try:
                    run = await runs.start(
                        conn, automation.name, {}, source="schedule", source_key=key, max_per_day=max_per_day, now=now
                    )
                except runs.RunRefused as err:
                    await conn.execute(
                        "UPDATE schedule_slots SET outcome = 'refused', reason = $3 WHERE automation_id = $1 AND slot = $2",
                        automation.id,
                        slot,
                        "; ".join(err.reasons),
                    )
                    refused += 1
                    continue
                await conn.execute(
                    "UPDATE schedule_slots SET run_id = $3 WHERE automation_id = $1 AND slot = $2",
                    automation.id,
                    slot,
                    run.id,
                )
                started += 1
    expired, lost = await runs.sweep(conn, now, grace_minutes=grace_minutes)
    return Tick(started=started, skipped=skipped, refused=refused, expired=expired, lost=lost)


async def run_clock(
    pool: Any,
    *,
    period_seconds: float,
    max_per_day: int,
    grace_minutes: int,
    now: Callable[[], datetime],
) -> None:
    """Forever, one tick a period. A failed tick is logged and the next one tries again: a clock that stops on the first
    database hiccup would leave every later time unhandled."""
    while True:
        try:
            async with pool.acquire() as conn:
                done = await tick(conn, now(), max_per_day=max_per_day, grace_minutes=grace_minutes)
            if done != Tick():
                log.info("automations clock: %s", done)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("automations clock: a tick failed")
        await asyncio.sleep(period_seconds)
