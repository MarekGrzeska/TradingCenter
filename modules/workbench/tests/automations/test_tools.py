"""The tool surface: reading for every caller, writing for the desk alone — the agent on the server is refused by the
package whatever its client offers — and no tool that deletes."""

from __future__ import annotations

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from automations import artifacts, roles, runs, skills

from .builders import principal, saved_automation


async def test_no_tool_deletes_or_changes_what_exists(app) -> None:
    names = {tool.name for tool in await app.state.mcp_server.list_tools()}

    assert names == {
        "list_skills", "read_skill", "save_skill", "list_artifacts", "read_artifact", "save_artifact",
        "list_automations", "save_automation", "run_automation", "list_runs", "read_run", "claim_run", "finish_run",
    }


def _calling_as(monkeypatch, application: str | None) -> None:
    monkeypatch.setattr(roles, "request_header", lambda name: None if application is None else principal(application))


@pytest.mark.db
@pytest.mark.parametrize("caller", ["agent", None])
async def test_the_agent_on_the_server_cannot_save_a_skill(app, pool, settings, monkeypatch, caller) -> None:
    app.state.pool, app.state.settings = pool, settings
    _calling_as(monkeypatch, caller)

    with pytest.raises(ToolError, match="writer role"):
        await app.state.mcp_server.call_tool("save_skill", {"name": "psv", "description": "d", "skill_md": "# x"})

    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM skills") == 0


@pytest.mark.db
async def test_claude_code_at_the_desk_saves_as_the_agent_and_anybody_reads(app, pool, settings, monkeypatch) -> None:
    app.state.pool, app.state.settings = pool, settings
    _calling_as(monkeypatch, "desk")
    await app.state.mcp_server.call_tool("save_skill", {"name": "psv", "description": "d", "skill_md": "# x"})

    _calling_as(monkeypatch, "agent")
    await app.state.mcp_server.call_tool("read_skill", {"name": "psv"})

    async with pool.acquire() as conn:
        assert (await skills.read(conn, "psv")).author == "agent"


@pytest.mark.db
@pytest.mark.parametrize("caller", ["desk", "terminal", None])
async def test_only_the_runner_claims_and_the_queue_is_left_as_it_was(app, pool, settings, monkeypatch, caller) -> None:
    app.state.pool, app.state.settings = pool, settings
    async with pool.acquire() as conn:
        await saved_automation(conn)
    _calling_as(monkeypatch, "desk")
    await app.state.mcp_server.call_tool("run_automation", {"name": "psv-us100", "input": {"url": "https://x"}})

    _calling_as(monkeypatch, caller)
    with pytest.raises(ToolError, match="runner role"):
        await app.state.mcp_server.call_tool("claim_run", {})

    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT status FROM runs") == "queued"


@pytest.mark.db
async def test_the_runner_claims_saves_the_runs_artifact_and_finishes_it(app, pool, settings, monkeypatch) -> None:
    app.state.pool, app.state.settings = pool, settings
    async with pool.acquire() as conn:
        await saved_automation(conn)
    _calling_as(monkeypatch, "desk")
    await app.state.mcp_server.call_tool("run_automation", {"name": "psv-us100", "input": {"url": "https://x"}})

    _calling_as(monkeypatch, "agent")
    _, claimed = await app.state.mcp_server.call_tool("claim_run", {})
    run_id = claimed["run"]["id"]
    await app.state.mcp_server.call_tool(
        "save_artifact", {"title": "PSV", "kind": "markdown", "collection": "psv-us100", "body": "# x", "run_id": run_id}
    )
    with pytest.raises(ToolError, match="writer role"):
        await app.state.mcp_server.call_tool(
            "save_artifact", {"title": "PSV", "kind": "markdown", "collection": "psv-us100", "body": "# x"}
        )
    await app.state.mcp_server.call_tool("finish_run", {"run_id": run_id, "status": "completed", "summary": "ok"})

    async with pool.acquire() as conn:
        row, saved = await runs.read(conn, run_id)
        [description] = await artifacts.listing(conn)
    assert (row["status"], [a["title"] for a in saved], description.author) == ("completed", ["PSV"], "run")


@pytest.mark.db
async def test_a_page_from_body_html_and_figures_is_saved_whole_and_says_what_it_left_off(
    app, pool, settings, monkeypatch
) -> None:
    from .test_compose import FakeCandles

    app.state.pool, app.state.settings, app.state.candles = pool, settings, FakeCandles()
    _calling_as(monkeypatch, "desk")
    figure = {
        "id": "FIG1", "symbol": "US100", "from": "2026-12-01T00:00:00Z", "aria": "US100 H1",
        "marks": [{"kind": "level", "price": 25100, "label": "call wall"}, {"kind": "level", "price": 40000, "label": "far"}],
    }

    _, saved = await app.state.mcp_server.call_tool(
        "save_artifact",
        {"title": "PSV", "kind": "html", "collection": "psv-us100", "body_html": "<main>@@FIG1@@</main>", "figures": [figure]},
    )

    assert saved["skipped"] == ["FIG1: far"]
    async with pool.acquire() as conn:
        _, body = await artifacts.read(conn, saved["id"])
    assert body.startswith("<!DOCTYPE html>") and "<svg " in body and "25 100 call wall" in body
