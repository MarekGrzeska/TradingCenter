"""Data for the tests: a skill, an artifact, an identity a request carries, and a client over the package's REST."""

from __future__ import annotations

import base64
import json
from contextlib import asynccontextmanager

import httpx
from tc_runtime.caller_access import PRINCIPAL_HEADER

from automations import automations, skills
from automations.artifacts import ArtifactDraft, ChartDrawings
from automations.automations import AutomationDraft, InputField, Schedule
from automations.skills import SkillDraft


def skill(name: str = "psv-us100", skill_md: str = "# PSV\n\nRead the article.", **files: str) -> SkillDraft:
    return SkillDraft(name=name, description="Analiza PSV na US100", skill_md=skill_md, files=dict(files))


def artifact(
    collection: str = "psv-us100",
    body: str = "<h1>Analiza</h1><svg><rect/></svg>",
    drawings: tuple[int, ...] | None = None,
    run_id: int | None = None,
) -> ArtifactDraft:
    return ArtifactDraft(
        title="Analiza US100 8.12",
        kind="html",
        collection=collection,
        body=body,
        summary="poziomy z artykułu",
        source_url="https://comparic.pl/strategia-psv/",
        symbol="US100",
        chart_drawings=None if drawings is None else ChartDrawings(symbol="US100", ids=list(drawings)),
        run_id=run_id,
    )


def automation(
    name: str = "psv-us100",
    *,
    tools: tuple[str, ...] = ("WebFetch", "mcp__tc-market__get_candles", "mcp__tc-chart-tools__draw_on_chart",
                              "mcp__tc-automations__save_artifact"),
    schedule: Schedule | None = None,
    enabled: bool = True,
    max_delay_minutes: int = 120,
    timeout_minutes: int = 20,
    max_turns: int = 80,
) -> AutomationDraft:
    return AutomationDraft(
        name=name,
        skill="psv-us100",
        description="Analiza PSV z artykułu",
        inputs=[InputField(name="url", required=True), InputField(name="title", default="Strategia PSV")],
        tools=list(tools),
        timeout_minutes=timeout_minutes,
        max_delay_minutes=max_delay_minutes,
        schedule=schedule,
        enabled=enabled,
        max_turns=max_turns,
    )


async def saved_automation(conn, draft: AutomationDraft | None = None) -> automations.Automation:
    """The skill it names and the automation, both in the store."""
    await skills.save(conn, skill(), "operator")
    found, _ = await automations.save(conn, draft or automation())
    return found


def principal(application: str) -> str:
    """What `EdgeAuth` writes for a token issued to `application`."""
    blob = {"claims": [{"typ": "azp", "val": application}]}
    return base64.b64encode(json.dumps(blob).encode()).decode()


@asynccontextmanager
async def rest(app, pool, settings, application: str):
    """The package's REST as `application` reaches it, over the pool the test filled."""
    app.state.pool = pool
    app.state.settings = settings
    headers = {PRINCIPAL_HEADER.decode(): principal(application)}
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://automations", headers=headers) as client:
        yield client


async def running(conn, name: str = "psv-us100", tools: tuple[str, ...] = ()) -> int:
    """A run of `name` the runner has claimed, given `tools`; the automation and its skill are saved first."""
    from datetime import UTC, datetime

    if await conn.fetchval("SELECT 1 FROM skills WHERE name = 'psv-us100'") is None:
        await skills.save(conn, skill(), "operator")
    draft = automation(name, tools=tools)
    await automations.save(conn, draft)
    from automations import runs

    now = datetime.now(UTC)
    started = await runs.start(conn, name, {"url": "https://x"}, source="operator", source_key=runs.operator_key(),
                               max_per_day=100, now=now)
    claimed = await runs.claim(conn, now)
    assert claimed is not None and claimed.id == started.id
    return started.id
