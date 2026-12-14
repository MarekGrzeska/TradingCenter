"""The research tools of an automation's run (`strategies-tools`): where they are published, and once each, against the
database, the limits the server holds whatever the skill says — the run's own strategies, its budget, no `demo`, and
always the broker's costs."""

from __future__ import annotations

import json

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from strategies import runs, store
from strategies.app import create_app
from strategies.automation_runs import Grant, RunNotGranted, _Run, decide
from strategies.config import Settings

from .fake_archive import archive_of
from .market import strategy
from .test_tools import MINUTES, RANGE, _NoWait

RESEARCH = {"automation_save_strategy", "automation_run_backtest", "automation_label_strategy"}
GIVEN = [f"mcp__tc-strategies__{tool}" for tool in sorted(RESEARCH)]
# Characters of the serialized `list_tools()` of the surface the runner reaches: the conversation's (19 000, test_tools)
# and the three research tools. Measured 22 070 on 14 December 2026.
RUNNER_SURFACE_CEILING_CHARS = 24_000


class _Runs:
    """The automations package's word, as a run 57 of lab-backtesty given `tools` would get it."""

    def __init__(self, status: str = "running", tools: list[str] | None = None) -> None:
        self.run = _Run(id=57, automation="lab-backtesty", status=status, tools=GIVEN if tools is None else tools)

    async def grant(self, run_id: int, tool: str) -> Grant:
        return decide(self.run, tool)


def _app(pool=None, *, given: _Runs | None = None, **settings):
    app = create_app(research_tools=True)
    app.state.settings = Settings(database_url="postgresql://localhost/x", _env_file=None, **settings)  # type: ignore[call-arg]
    app.state.pool = pool
    app.state.archive = archive_of(MINUTES)
    app.state.queue = _NoWait()
    app.state.automation_runs = given or _Runs()
    return app


async def _call(app, name: str, **arguments):
    _, structured = await app.state.mcp_server.call_tool(name, {"run_id": 57, **arguments})
    return structured


def test_a_run_that_ended_or_was_not_given_the_tool_is_refused() -> None:
    with pytest.raises(RunNotGranted, match="the run 57 is completed"):
        decide(_Run(id=57, automation="lab", status="completed", tools=GIVEN), "automation_run_backtest")
    with pytest.raises(RunNotGranted, match="was not given mcp__tc-strategies__automation_run_backtest"):
        decide(_Run(id=57, automation="lab", status="running", tools=GIVEN[:1]), "automation_run_backtest")


async def test_only_the_runners_surface_carries_them_and_only_beside_the_automations_package() -> None:
    app = create_app(research_tools=True)
    names = {t.name for t in await app.state.mcp_server.list_tools()}
    surface = json.dumps(
        [t.model_dump(exclude_none=True) for t in await app.state.mcp_server.list_tools()],
        separators=(",", ":"), ensure_ascii=False,
    )

    assert RESEARCH <= names
    assert not RESEARCH & {t.name for t in await app.state.conversation_mcp_server.list_tools()}
    assert not RESEARCH & {t.name for t in await app.state.team_mcp_server.list_tools()}
    assert not RESEARCH & {t.name for t in await create_app().state.mcp_server.list_tools()}
    assert len(surface) <= RUNNER_SURFACE_CEILING_CHARS, len(surface)


@pytest.mark.db
async def test_a_runs_strategy_is_the_automations_from_birth_with_its_labels(pool) -> None:
    saved = await _call(_app(pool), "automation_save_strategy", document=strategy(), group="Laboratorium",
                        status="research", tags=["h-031"])
    async with pool.acquire() as conn:
        found = await store.get_strategy(conn, saved["strategy_id"])
        revision = await store.get_revision(conn, saved["strategy_id"], 1)

    assert (found.origin, found.origin_automation, found.origin_run_id) == ("automation", "lab-backtesty", 57)
    assert (found.group, found.status, found.tags, revision.author) == ("Laboratorium", "research", ["h-031"], "automation")


@pytest.mark.db
async def test_a_run_changes_no_strategy_of_the_operators(pool) -> None:
    from strategies.documents import check

    checked, _ = await check(strategy(), archive_of(MINUTES))
    assert checked is not None
    theirs = await store.create(pool, checked, "operator")
    app = _app(pool)

    with pytest.raises(ToolError, match="was not created by the automation lab-backtesty"):
        await _call(app, "automation_save_strategy", document=strategy(name="inna"), strategy_id=theirs.strategy_id,
                    based_on=1)
    with pytest.raises(ToolError, match="was not created by the automation lab-backtesty"):
        await _call(app, "automation_label_strategy", strategy_ids=[theirs.strategy_id], add_tags=["x"])
    with pytest.raises(ToolError, match="only its own automation's strategies"):
        await _call(app, "automation_run_backtest", strategy_id=theirs.strategy_id, **RANGE)

    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM strategy_revisions") == 1
        assert await conn.fetchval("SELECT count(*) FROM runs") == 0


@pytest.mark.db
async def test_a_run_may_not_set_demo_and_its_status_stays(pool) -> None:
    app = _app(pool)
    saved = await _call(app, "automation_save_strategy", document=strategy())

    with pytest.raises(ToolError, match="may not set the status `demo`"):
        await _call(app, "automation_label_strategy", strategy_ids=[saved["strategy_id"]], status="demo")

    async with pool.acquire() as conn:
        assert (await store.get_strategy(conn, saved["strategy_id"])).status == "new"


@pytest.mark.db
async def test_a_strategy_the_operator_made_live_is_out_of_the_runs_reach(pool) -> None:
    app = _app(pool)
    saved = await _call(app, "automation_save_strategy", document=strategy())
    async with pool.acquire() as conn:
        await conn.execute("UPDATE strategies SET status = 'live' WHERE id = $1", saved["strategy_id"])

    with pytest.raises(ToolError, match="is `live`, the operator's decision"):
        await _call(app, "automation_label_strategy", strategy_ids=[saved["strategy_id"]], status="rejected")
    with pytest.raises(ToolError, match="is `live`, the operator's decision"):
        await _call(app, "automation_save_strategy", document=strategy(name="inna"), strategy_id=saved["strategy_id"],
                    based_on=1)

    async with pool.acquire() as conn:
        assert (await store.get_strategy(conn, saved["strategy_id"])).status == "live"


@pytest.mark.db
async def test_a_group_born_in_another_case_takes_the_spelling_in_use(pool) -> None:
    app = _app(pool)
    await _call(app, "automation_save_strategy", document=strategy(), group="Laboratorium")
    second = await _call(app, "automation_save_strategy", document=strategy(name="druga"), group="laboratorium")

    async with pool.acquire() as conn:
        assert (await store.get_strategy(conn, second["strategy_id"])).group == "Laboratorium"


@pytest.mark.db
async def test_a_backtest_past_the_budget_is_refused_and_queues_nothing_and_each_has_the_brokers_costs(pool) -> None:
    app = _app(pool, max_backtests_per_automation_run=1)
    saved = await _call(app, "automation_save_strategy", document=strategy())

    first = await _call(app, "automation_run_backtest", strategy_id=saved["strategy_id"], **RANGE)
    with pytest.raises(ToolError, match="budget of 1 backtests"):
        await _call(app, "automation_run_backtest", strategy_id=saved["strategy_id"], **RANGE)
    async with pool.acquire() as conn:
        row = await runs.get_run(conn, first["run_id"])
        queued = await conn.fetchval("SELECT count(*) FROM runs")

    assert first["costs_source"] == "broker" and queued == 1
    assert row is not None and (row.requested_by, row.automation_run_id) == ("automation", 57)


@pytest.mark.db
async def test_a_run_that_ended_writes_nothing(pool) -> None:
    with pytest.raises(ToolError, match="only a running run writes"):
        await _call(_app(pool, given=_Runs(status="failed")), "automation_save_strategy", document=strategy())

    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM strategies") == 0
