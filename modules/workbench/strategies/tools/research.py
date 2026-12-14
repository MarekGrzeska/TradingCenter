"""The research tools of an automation's run (`strategies-tools`): save a strategy, label it and backtest it — in the
run's name, only while the automations package says the run is running and was given the tool, only on the strategies
that run's automation created, within the run's budget, and always with the broker's costs. Published on the surface the
runner reaches and nowhere else: not to the conversation, not to a team."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import AwareDatetime, Field, ValidationError

from .. import labels, runs, store
from ..archive import ArchiveUnavailable
from ..automation_runs import AutomationRuns, Grant, RunNotGranted
from ..broker_costs import BrokerCostsMissing
from ..document import execution_of
from ..labels import LabelChange, Origin, Status
from ..runs import RunIn
from ..summary import summarize
from ._shared import WRITES, ToolContext, refusal
from .authoring import Labelled, LabelsResult, SaveResult, _check
from .running import WAIT_SECONDS, RunResult, _headline

TOOLS = ("automation_save_strategy", "automation_run_backtest", "automation_label_strategy")


def _runs(ctx: ToolContext) -> AutomationRuns:
    found = getattr(ctx.state, "automation_runs", None)
    if found is None:
        raise refusal("the automations package is not part of this process now; nothing was written")
    return found


async def _granted(ctx: ToolContext, run_id: int, tool: str) -> Grant:
    try:
        return await _runs(ctx).grant(run_id, tool)
    except RunNotGranted as err:
        raise refusal(str(err)) from None


def _status_refused(status: str | None) -> None:
    if status in store.OPERATORS_STATUSES:
        raise refusal(f"a run may not set the status `{status}`: that is the operator's decision; nothing was changed")


def register(mcp: FastMCP, ctx: ToolContext) -> None:
    @mcp.tool(annotations=WRITES)
    async def automation_save_strategy(
        run_id: int,
        document: dict[str, Any],
        strategy_id: int | None = None,
        based_on: int | None = None,
        group: str | None = None,
        status: Status | None = None,
        tags: list[str] | None = None,
    ) -> SaveResult:
        """For a run of an automation: saves a strategy document as a new strategy of this automation — born with
        `group`, `status` and `tags` — or, with `strategy_id` and `based_on`, as the next revision of one this automation
        created. The same check as save_strategy; counted against the run's budget of saves."""
        grant = await _granted(ctx, run_id, "automation_save_strategy")
        _status_refused(status)
        birth = LabelChange(group, status, tags or [], [])
        if strategy_id is not None and based_on is None:
            raise refusal("pass based_on: the revision you read with read_strategy and changed")
        if strategy_id is not None and not birth.empty:
            raise refusal("group, status and tags are set at birth only; label a revised strategy with "
                          "automation_label_strategy. Nothing was saved")
        if strategy_id is None and (problems := [] if birth.empty else labels.check(birth)):
            raise refusal("the labels cannot be set; nothing was saved", problems)
        checked, problems = await _check(ctx, document)
        if checked is None:
            raise refusal("the document is not a valid strategy; nothing was saved", problems)
        # Asked again after the slow check, so a run ended meanwhile writes nothing.
        grant = await _granted(ctx, run_id, "automation_save_strategy")
        run = store.AutomationRun(grant.run_id, grant.automation, ctx.state.settings.max_saves_per_automation_run)
        pool = ctx.state.pool
        try:
            if strategy_id is None:
                saved = await store.create(
                    pool, checked, "automation", Origin("automation", grant.automation, grant.run_id), run=run,
                    labels_at_birth=birth,
                )
            else:
                saved = await store.save_revision(pool, strategy_id, checked, "automation", based_on, run=run)
        except store.NotFound:
            raise refusal(f"strategy {strategy_id} does not exist") from None
        except (store.NotTheRunsOwn, store.BudgetSpent) as err:
            raise refusal(f"{err}; nothing was saved") from None
        except store.Conflict as err:
            raise refusal(f"revision {err.latest} was saved after revision {based_on}; nothing was saved") from None
        return SaveResult(
            strategy_id=saved.strategy_id, revision=saved.revision, created=saved.created,
            summary=summarize(checked.canonical), changes=[],
            next_step="Backtest it with automation_run_backtest; the run's own budget counts every run.",
        )

    @mcp.tool(annotations=WRITES)
    async def automation_label_strategy(
        run_id: int,
        strategy_ids: list[Annotated[int, Field(ge=1, le=2**63 - 1)]],
        group: str | None = None,
        status: Status | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
    ) -> LabelsResult:
        """For a run of an automation: sets the group, status or tags of strategies this automation created — never the
        status demo or live. No revision, no trial."""
        grant = await _granted(ctx, run_id, "automation_label_strategy")
        _status_refused(status)
        change = LabelChange(group, status, add_tags or [], remove_tags or [])
        if not 1 <= len(strategy_ids) <= labels.MAX_STRATEGIES:
            raise refusal(f"name 1 to {labels.MAX_STRATEGIES} strategies")
        if problems := labels.check(change):
            raise refusal("the labels cannot be set; nothing was changed", problems)
        async with ctx.state.pool.acquire() as conn:
            try:
                changed = await store.set_labels(conn, strategy_ids, change, owner=grant.automation)
            except store.NotTheRunsOwn as err:
                raise refusal(f"{err}; nothing was changed") from None
            except store.LabelsRefused as err:
                raise refusal("the labels cannot be set; nothing was changed", err.all_problems()) from None
        return LabelsResult(strategies=[
            Labelled(id=s.id, name=s.name, group=s.group, status=s.status, tags=s.tags) for s in changed
        ])

    @mcp.tool(annotations=WRITES)
    async def automation_run_backtest(
        run_id: int,
        strategy_id: int,
        start: AwareDatetime,
        end: AwareDatetime,
        revision: int | None = None,
        params: dict[str, float] | None = None,
        capital: float = 10_000.0,
        seed: int = 1,
    ) -> RunResult:
        """For a run of an automation: backtests a strategy this automation created over [start, end) (UTC), always with
        the instrument's cost profile or the broker's costs. Every run is a counted trial and counts against the run's
        budget of backtests. Waits up to 20 s; a longer run answers with its id, for read_backtest later."""
        grant = await _granted(ctx, run_id, "automation_run_backtest")
        pool = ctx.state.pool
        budget = ctx.state.settings.max_backtests_per_automation_run
        async with pool.acquire() as conn:
            try:
                summary = await store.get_strategy(conn, strategy_id)
                found = await store.get_revision(conn, strategy_id, revision)
            except store.NotFound:
                raise refusal(f"strategy {strategy_id} has no revision {revision or ''}".strip()) from None
            if summary.origin_automation != grant.automation:
                raise refusal(
                    f"strategy {strategy_id} was not created by the automation {grant.automation}; a run backtests "
                    "only its own automation's strategies, and nothing was queued"
                )
            if summary.status in store.OPERATORS_STATUSES:
                raise refusal(f"strategy {strategy_id} is `{summary.status}`, the operator's decision; a run no "
                              "longer backtests it, and nothing was queued")
            try:
                request = RunIn.model_validate({
                    "strategy_id": strategy_id, "revision": found.n, "from": start, "to": end,
                    "params": params or {}, "capital": capital, "seed": seed,
                })
            except ValidationError as err:
                raise refusal(f"the run cannot be queued: {err.errors()[0]['msg']}") from None
            declared = found.document.get("params", {})
            problems = runs.check_request(
                request, declared, execution_of(found.document), ctx.state.settings.max_execution_bars
            )
            if problems:
                raise refusal("the run cannot be queued", problems)
            try:
                costs = await runs.resolved_costs(conn, ctx.state.archive, request, found.document["symbol"])
                margin = await runs.resolved_margin(conn, ctx.state.archive, found.document)
            except (BrokerCostsMissing, ArchiveUnavailable) as err:
                raise refusal(f"the broker's costs or deposit cannot be read, and a run is never made without them: "
                              f"{err}; nothing was queued") from None
            # Asked again after reading the broker, so a run ended meanwhile queues nothing.
            grant = await _granted(ctx, run_id, "automation_run_backtest")
            async with conn.transaction():
                await conn.execute(
                    "SELECT pg_advisory_xact_lock($1, $2)", store.RUN_BUDGET_LOCK_CLASS, grant.run_id % 2**31
                )
                queued = await conn.fetchval("SELECT count(*) FROM runs WHERE automation_run_id = $1", grant.run_id)
                if queued >= budget:
                    raise refusal(
                        f"the run's budget of {budget} backtests (max_backtests_per_automation_run) is spent; "
                        "nothing was queued"
                    )
                queued_id = await runs.enqueue(
                    conn, request, found.n, runs.resolved_params(request, declared), costs, "automation", margin,
                    automation_run_id=grant.run_id,
                )
        queue = ctx.state.queue
        queue.listen(queued_id)
        queue.wake()
        await queue.wait_for(queued_id, WAIT_SECONDS)
        async with pool.acquire() as conn:
            row = await runs.get_run(conn, queued_id)
        assert row is not None
        done = row.status == "done"
        return RunResult(
            run_id=queued_id, strategy_id=strategy_id, revision=found.n, status=row.status, reason=row.reason,
            costs=costs.costs.model_dump(mode="json"), costs_source=costs.source, headline=_headline(row.report),
            next_step="read_backtest gives every number" if done else "still computing; read_backtest tells when it is done",
        )
