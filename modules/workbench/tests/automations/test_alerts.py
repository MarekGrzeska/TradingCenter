"""The package and the alerts package: a run a rule asks for comes only from inside the process, and a run that ends is
handed over once — marked only after the alerts package said yes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from tc_runtime.caller_access import in_process

from automations import artifacts, runs
from automations.alerts import EVENT_TYPE, Publisher, RunAnnouncer

from .builders import artifact, rest, saved_automation

NOW = datetime(2026, 12, 9, 5, 40, tzinfo=UTC)
FIRE = {"automation": "psv-us100", "input": {"url": "https://comparic.pl/psv"}, "source_key": "alerts:fire:7"}

pytestmark = pytest.mark.db


async def test_a_run_in_a_rules_name_is_refused_from_outside_and_one_per_fire_from_inside(app, pool, settings) -> None:
    async with pool.acquire() as conn:
        await saved_automation(conn)

    async with rest(app, pool, settings, "terminal") as terminal:
        outside = await terminal.post("/runs", json=FIRE)
    transport = httpx.ASGITransport(app=in_process(app, "the alerts package"))
    async with httpx.AsyncClient(transport=transport, base_url="http://automations") as alerts:
        first = await alerts.post("/runs", json=FIRE)
        again = await alerts.post("/runs", json=FIRE)
        disabled = await alerts.post("/runs", json={**FIRE, "automation": "nothing", "source_key": "alerts:fire:8"})

    assert outside.status_code == 403
    assert first.status_code == 201 and first.json()["created"] is True
    assert again.json() == {**first.json(), "created": False}
    assert disabled.status_code == 422 and disabled.json()["reasons"] == ["there is no automation nothing"]
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT source FROM runs") == "alert"


class FakeAlerts:
    """The alerts package's two routes as the announcer calls them; `down` answers nothing."""

    def __init__(self) -> None:
        self.events: list[dict] = []
        self.types: list[str] = []
        self.down = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("down", request=request)
        if request.method == "PUT":
            self.types.append(request.url.path.rsplit("/", 1)[-1])
            return httpx.Response(204)
        import json

        self.events.append(json.loads(request.content))
        return httpx.Response(201, json={"id": len(self.events), "duplicate": False, "fires": 0})


async def ended_run(conn, *, with_artifact: bool) -> int:
    await saved_automation(conn)
    started = await runs.start(
        conn, "psv-us100", {"url": "https://comparic.pl/psv"}, source="schedule", source_key="schedule:1:x",
        max_per_day=20, now=NOW,
    )
    await runs.claim(conn, NOW)
    if with_artifact:
        await artifacts.save(conn, artifact(run_id=started.id), "run", max_per_run=5)
    await runs.finish(conn, started.id, "completed", reason=None, summary="done", result=None, now=NOW + timedelta(minutes=3))
    return started.id


async def test_a_finished_run_is_handed_over_with_its_artifact_and_marked_only_once_accepted(pool) -> None:
    alerts = FakeAlerts()
    async with pool.acquire() as conn:
        run_id = await ended_run(conn, with_artifact=True)
    client = httpx.AsyncClient(transport=httpx.MockTransport(alerts.handler), base_url="http://alerts")
    announcer = RunAnnouncer(pool, Publisher(client), "https://terminal.example")

    alerts.down = True
    assert await announcer.run(NOW + timedelta(minutes=4)) == 0
    alerts.down = False
    assert await announcer.run(NOW + timedelta(minutes=5)) == 1
    assert await announcer.run(NOW + timedelta(minutes=6)) == 0

    assert alerts.types == [EVENT_TYPE]
    [event] = alerts.events
    assert event["attributes"] == {
        "automation": "psv-us100", "run_id": run_id, "status": "completed", "reason": "", "started_by": "schedule",
        "artifact_id": 1, "artifact_title": "Analiza US100 8.12",
    }
    assert "tradingcenter://artifacts/1" in event["text"]
    assert "https://terminal.example/artifacts?id=1" in event["text"]


async def test_a_run_that_expired_in_the_queue_is_news_too(pool) -> None:
    alerts = FakeAlerts()
    async with pool.acquire() as conn:
        await saved_automation(conn)
        await runs.start(conn, "psv-us100", {"url": "u"}, source="alert", source_key="alerts:fire:1", max_per_day=20, now=NOW)
        await runs.sweep(conn, NOW + timedelta(hours=3), grace_minutes=10)
    client = httpx.AsyncClient(transport=httpx.MockTransport(alerts.handler), base_url="http://alerts")

    await RunAnnouncer(pool, Publisher(client), "").run(NOW + timedelta(hours=3))

    [event] = alerts.events
    assert (event["attributes"]["status"], event["attributes"]["started_by"]) == ("expired", "alert")
    assert "waited longer than 120 minutes" in event["text"]
