"""The clock: a scheduled time gives at most one run, a time missed by less than an hour is made up, and one missed by
more is recorded as skipped."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from automations.automations import Schedule
from automations.runs import WARSAW
from automations.schedule import outcome, slots_between, tick

from .builders import automation, saved_automation

WEEKDAYS = Schedule(times=["06:30", "21:00"], days=[1, 2, 3, 4, 5])


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=WARSAW)


def test_the_times_of_a_weekday_schedule_between_two_instants_skip_the_weekend() -> None:
    # Friday 11 December 20:00 to Monday 14 December 07:00.
    assert slots_between(WEEKDAYS, at(11, 20), at(14, 7)) == [at(11, 21), at(14, 6, 30)]


def test_a_time_less_than_an_hour_old_is_made_up_and_an_older_one_skipped() -> None:
    assert outcome(at(9, 6, 30), at(9, 7, 30)) == "start"
    assert outcome(at(9, 6, 30), at(9, 7, 31)) == "skip"


async def _tick(conn, now: datetime):
    return await tick(conn, now.astimezone(UTC), max_per_day=20, grace_minutes=10)


@pytest.mark.db
async def test_two_ticks_in_the_same_minute_give_one_run_of_that_time(db) -> None:
    found = await saved_automation(db, automation(schedule=WEEKDAYS))
    await db.execute("UPDATE automations SET updated_at = $1, input_schema = '{}' WHERE id = $2", at(9, 5), found.id)

    first = await _tick(db, at(9, 6, 30))
    second = await _tick(db, at(9, 6, 30))

    assert (first.started, second.started) == (1, 0)
    assert await db.fetchval("SELECT source_key FROM runs") == f"schedule:{found.id}:2026-12-09 06:30"


@pytest.mark.db
async def test_a_process_up_three_hours_late_records_the_time_as_skipped_and_starts_nothing(db) -> None:
    found = await saved_automation(db, automation(schedule=WEEKDAYS))
    await db.execute("UPDATE automations SET updated_at = $1 WHERE id = $2", at(8, 22), found.id)

    done = await _tick(db, at(9, 9, 40))

    assert (done.started, done.skipped) == (0, 1)
    assert await db.fetchval("SELECT count(*) FROM runs") == 0
    assert await db.fetchval("SELECT outcome FROM schedule_slots WHERE slot = $1", at(9, 6, 30)) == "skipped"


@pytest.mark.db
async def test_a_scheduled_time_the_ceiling_refuses_is_recorded_with_the_reason_and_not_tried_again(db) -> None:
    found = await saved_automation(db, automation(schedule=WEEKDAYS))
    await db.execute("UPDATE automations SET updated_at = $1, input_schema = '{}' WHERE id = $2", at(9, 5), found.id)

    first = await tick(db, at(9, 6, 31).astimezone(UTC), max_per_day=0, grace_minutes=10)
    again = await tick(db, at(9, 6, 32).astimezone(UTC), max_per_day=20, grace_minutes=10)

    assert (first.refused, again.started) == (1, 0)
    reason = await db.fetchval("SELECT reason FROM schedule_slots WHERE outcome = 'refused'")
    assert "daily ceiling" in reason
