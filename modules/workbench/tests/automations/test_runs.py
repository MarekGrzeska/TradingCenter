"""Runs: one per source, under a daily ceiling, claimed at most once, ended once, and ended by the sweep when nobody
else will."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from automations import runs
from automations.runs import day_start, may_move, runner_connected

from .builders import automation, saved_automation

NOW = datetime(2026, 12, 9, 5, 40, tzinfo=UTC)
URL = {"url": "https://comparic.pl/strategia-psv"}


@pytest.mark.parametrize(
    ("current", "to", "allowed"),
    [
        ("queued", "running", True),
        ("queued", "expired", True),
        ("running", "completed", True),
        ("running", "queued", False),
        ("failed", "completed", False),
        ("expired", "running", False),
    ],
)
def test_an_ended_run_moves_nowhere_and_a_run_never_goes_back(current: str, to: str, allowed: bool) -> None:
    assert may_move(current, to) is allowed


def test_the_day_starts_at_midnight_in_warsaw_and_the_runner_is_gone_after_three_periods() -> None:
    assert day_start(datetime(2026, 12, 8, 23, 30, tzinfo=UTC)) == datetime(2026, 12, 9, tzinfo=runs.WARSAW)
    assert runner_connected(NOW - timedelta(minutes=2), NOW, 60)
    assert not runner_connected(NOW - timedelta(minutes=10), NOW, 60)
    assert not runner_connected(None, NOW, 60)


async def _start(conn, key: str = "alerts:fire:7", given: dict | None = None, **kw):
    return await runs.start(
        conn, "psv-us100", URL if given is None else given, source="alert", source_key=key,
        max_per_day=kw.pop("max_per_day", 20), now=kw.pop("now", NOW),
    )


@pytest.mark.db
async def test_the_same_source_gives_one_run_and_the_second_request_is_answered_with_it(db) -> None:
    await saved_automation(db)

    first = await _start(db)
    again = await _start(db)

    assert (again.id, again.created) == (first.id, False)
    assert await db.fetchval("SELECT count(*) FROM runs") == 1


@pytest.mark.db
async def test_a_run_is_refused_for_a_missing_field_a_disabled_automation_and_the_daily_ceiling(db) -> None:
    await saved_automation(db)

    with pytest.raises(runs.RunRefused, match="input.url: required") as missing:
        await _start(db, given={})
    await _start(db, "k1", max_per_day=1)
    with pytest.raises(runs.RunRefused, match="daily ceiling of 1") as ceiling:
        await _start(db, "k2", max_per_day=1)
    await saved_automation(db, automation(enabled=False))
    with pytest.raises(runs.RunRefused, match="disabled") as disabled:
        await _start(db, "k3")

    assert (missing.value.code, ceiling.value.code, disabled.value.code) == ("input", "ceiling", "disabled")
    assert await db.fetchval("SELECT count(*) FROM runs") == 1


@pytest.mark.db
async def test_two_claims_at_once_give_the_one_waiting_run_to_exactly_one(pool) -> None:
    async with pool.acquire() as conn:
        await saved_automation(conn)
        await _start(conn)

    async def claim():
        async with pool.acquire() as conn:
            return await runs.claim(conn, NOW)

    got = await asyncio.gather(claim(), claim())

    [claimed] = [run for run in got if run is not None]
    assert got.count(None) == 1
    assert (claimed.input, claimed.skill.name, claimed.skill.n, claimed.timeout_minutes) == (
        {**URL, "title": "Strategia PSV"}, "psv-us100", 1, 20,
    )
    async with pool.acquire() as conn:
        assert await runs.claim(conn, NOW) is None
        assert await conn.fetchval("SELECT last_claim_at FROM runner_state") == NOW


@pytest.mark.db
async def test_a_run_ends_once_and_a_second_end_leaves_it_as_it_was(db) -> None:
    await saved_automation(db)
    started = await _start(db)
    await runs.claim(db, NOW)

    await runs.finish(db, started.id, "failed", reason="timeout", summary=None, result=None, now=NOW)
    with pytest.raises(runs.RunRefused, match="is failed"):
        await runs.finish(db, started.id, "completed", reason=None, summary="ok", result=None, now=NOW)

    row, _ = await runs.read(db, started.id)
    assert (row["status"], row["reason"]) == ("failed", "timeout")


@pytest.mark.db
async def test_a_cancelled_run_is_never_claimed(db) -> None:
    await saved_automation(db)
    started = await _start(db)

    assert await runs.cancel(db, started.id, NOW) == "queued"
    assert await runs.claim(db, NOW) is None


@pytest.mark.db
async def test_the_sweep_expires_a_run_the_runner_never_took_and_loses_one_that_never_came_back(db) -> None:
    await saved_automation(db, automation(max_delay_minutes=120, timeout_minutes=20))
    taken = await _start(db, "k1", now=NOW - timedelta(minutes=40))
    await runs.claim(db, NOW - timedelta(minutes=31))
    waiting = await _start(db, "k2", now=NOW - timedelta(minutes=121))
    assert await runs.sweep(db, NOW, grace_minutes=10) == (1, 1)

    assert (await runs.read(db, waiting.id))[0]["status"] == "expired"
    assert [(await runs.read(db, taken.id))[0][k] for k in ("status", "reason")] == ["failed", "lost"]


@pytest.mark.db
async def test_the_state_shows_a_runner_unseen_for_ten_minutes_as_not_connected(app, pool, settings) -> None:
    from .builders import rest

    async with pool.acquire() as conn:
        await saved_automation(conn)
        await _start(conn)
        await conn.execute("INSERT INTO runner_state (id, last_claim_at) VALUES (1, $1)", NOW - timedelta(minutes=10))
    app.state.now = lambda: NOW

    async with rest(app, pool, settings, "terminal") as terminal:
        state = (await terminal.get("/status")).json()

    assert state == {
        "runner_connected": False, "last_claim_at": "2026-12-09T05:30:00Z", "queued": 1, "running": 0, "today": 1,
        "max_runs_per_day": 20, "alerts_connected": False, "candles_connected": False,
    }
