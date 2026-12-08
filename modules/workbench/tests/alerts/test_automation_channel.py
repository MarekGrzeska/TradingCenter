"""The third channel: a fire that starts an automation. Its state is its own — Telegram and push neither wait for it nor
stop it — one fire asks for one run, a refusal is final, and the rule's cool-down and cap hold it as they hold a message."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from alerts import publishing, store
from alerts.automations import ABSENT, Start
from alerts.contract import EventIn
from alerts.delivery import Deliverer
from alerts.gateway import Sent

from .builders import FakeAutomations, condition, event, rule

T0 = datetime(2026, 12, 9, 5, 40, tzinfo=UTC)
NEWS_SCHEMA = {"type": "object", "properties": {"source": {"type": "string"}, "url": {"type": "string"}}}

pytestmark = pytest.mark.db


async def starting_fire(pool, *, at: datetime = T0, edge: int = 0, given=None, **overrides) -> tuple[int, int]:
    """A rule that starts the analysis, and a fire of it as the clock left it."""
    values = {"cooldown_seconds": 0, "automation": "psv-us100", "automation_input": {"url": "{url}"}, **overrides}
    async with pool.acquire() as conn:
        row = await store.insert_rule(conn, rule(condition(), **values), created_by="operator", now=at)
        fire = await store.record_fire(
            conn,
            row["id"],
            edge_at=at + timedelta(seconds=edge),
            text="Strategia PSV",
            value=1.0,
            now=at,
            automation_input={"url": "https://comparic.pl/psv"} if given is None else given,
        )
    assert fire is not None
    return row["id"], fire


async def automation_of(db, fire: int) -> tuple[str | None, int | None, str | None]:
    row = await db.fetchrow("SELECT automation_state, automation_run_id, automation_reason FROM fires WHERE id = $1", fire)
    return row["automation_state"], row["automation_run_id"], row["automation_reason"]


async def test_a_run_is_started_while_telegram_is_still_being_retried_and_never_asked_for_twice(
    pool, settings, door, db
) -> None:
    automations = FakeAutomations()
    _, fire = await starting_fire(pool)
    door.answers = [Sent(ok=False, transient=True, retry_after_seconds=30, reason="Telegram is away")]
    deliverer = Deliverer(pool, settings, door, None, automations)  # type: ignore[arg-type]

    await deliverer.run(T0)
    assert await automation_of(db, fire) == ("started", 41, None)
    assert (await db.fetchval("SELECT state FROM fires WHERE id = $1", fire)) == "pending"

    await deliverer.run(T0 + timedelta(seconds=31))

    assert (await db.fetchval("SELECT state FROM fires WHERE id = $1", fire)) == "delivered"
    assert automations.asked == [("psv-us100", {"url": "https://comparic.pl/psv"}, fire)]


async def test_a_package_that_did_not_answer_is_asked_again_for_the_same_fire(pool, settings, db) -> None:
    automations = FakeAutomations()
    automations.down = True
    _, fire = await starting_fire(pool, destination=None)
    deliverer = Deliverer(pool, settings, None, None, automations)  # type: ignore[arg-type]

    await deliverer.run(T0)
    assert await automation_of(db, fire) == (None, None, None)
    automations.down = False
    await deliverer.run(T0 + timedelta(minutes=5))

    assert [asked[2] for asked in automations.asked] == [fire, fire]
    assert await automation_of(db, fire) == ("started", 42, None)
    assert (await db.fetchval("SELECT state FROM fires WHERE id = $1", fire)) == "delivered"


async def test_a_refusal_is_final_and_a_rule_that_only_runs_says_why(pool, settings, db) -> None:
    automations = FakeAutomations()
    automations.answers = [Start(refusal="the daily ceiling of 20 runs is reached")]
    _, fire = await starting_fire(pool, destination=None)
    deliverer = Deliverer(pool, settings, None, None, automations)  # type: ignore[arg-type]

    await deliverer.run(T0)
    await deliverer.run(T0 + timedelta(minutes=5))

    assert len(automations.asked) == 1
    assert await automation_of(db, fire) == ("refused", None, "the daily ceiling of 20 runs is reached")
    row = await db.fetchrow("SELECT state, reason FROM fires WHERE id = $1", fire)
    assert (row["state"], row["reason"]) == ("refused", "automation: the daily ceiling of 20 runs is reached")


async def test_without_the_package_the_run_is_refused_and_telegram_still_tells(pool, settings, door, db) -> None:
    _, fire = await starting_fire(pool)

    await Deliverer(pool, settings, door, None, None).run(T0)

    assert await automation_of(db, fire) == ("refused", None, ABSENT)
    assert door.sent == [("phone", "Strategia PSV")]


async def test_a_fire_over_the_rules_cap_starts_nothing(pool, settings, db) -> None:
    automations = FakeAutomations()
    rule_id, _ = await starting_fire(pool, destination=None, max_per_hour=1)
    _, second = await starting_fire(pool, destination=None, edge=1, name="second")
    await db.execute("UPDATE fires SET rule_id = $1 WHERE id = $2", rule_id, second)

    await Deliverer(pool, settings, None, None, automations).run(T0)  # type: ignore[arg-type]

    assert len(automations.asked) == 1
    assert (await db.fetchval("SELECT state FROM fires WHERE id = $1", second)) == "throttled"


async def test_a_one_time_rule_that_only_runs_switches_off_once_the_run_is_accepted(pool, settings, db) -> None:
    rule_id, _ = await starting_fire(pool, destination=None, mode="once")

    await Deliverer(pool, settings, None, None, FakeAutomations()).run(T0)  # type: ignore[arg-type]

    assert await db.fetchval("SELECT enabled FROM rules WHERE id = $1", rule_id) is False


async def test_an_event_fills_the_input_from_its_attributes_and_a_second_inside_the_cool_down_starts_nothing(
    pool, db
) -> None:
    async with pool.acquire() as conn:
        await store.upsert_event_type(conn, "social.news.arrived", description="news", schema=NEWS_SCHEMA, announced_by="test")
        await store.insert_rule(
            conn,
            rule(
                event(event_type="social.news.arrived"),
                destination=None,
                cooldown_seconds=1800,
                automation="psv-us100",
                automation_input={"url": "{url}"},
            ),
            created_by="operator",
            now=T0,
        )
        for minute, key in ((0, "a"), (5, "b")):
            await publishing.publish(
                conn,
                EventIn(
                    type="social.news.arrived",
                    source_key=key,
                    attributes={"source": "comparic", "url": f"https://comparic.pl/{key}"},
                    text=key,
                ),
                now=T0 + timedelta(minutes=minute),
            )

    fires = await db.fetch("SELECT automation_input FROM fires")
    assert [json.loads(row["automation_input"]) for row in fires] == [{"url": "https://comparic.pl/a"}]
    assert await db.fetchval("SELECT count(*) FROM rule_checks WHERE outcome = 'cooldown'") == 1
