"""The tool surface: reading for every caller, writing for the desk alone — the agent on the server is refused by the
package whatever its client offers — and no tool that deletes."""

from __future__ import annotations

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from automations import artifacts, automations, roles, runs, skills

from .builders import artifact, principal, saved_automation, skill


async def test_no_tool_deletes_or_changes_what_exists_but_a_hint_no_run_received(app) -> None:
    names = {tool.name for tool in await app.state.mcp_server.list_tools()}

    assert names == {
        "list_skills", "read_skill", "save_skill", "list_artifacts", "read_artifact", "save_artifact",
        "list_automations", "list_run_tools", "save_automation", "run_automation", "list_runs", "read_run",
        "claim_run", "finish_run", "leave_questions", "read_operator_input", "list_questions", "answer_question",
        "skip_question", "save_hint", "delete_hint",
    }


async def test_the_conversation_writes_no_skill_or_artifact_deletes_only_an_automation_and_is_not_the_runner(app) -> None:
    names = {tool.name for tool in await app.state.conversation_mcp_server.list_tools()}

    assert names == {
        "list_skills", "read_skill", "list_artifacts", "read_artifact", "list_automations", "list_run_tools",
        "create_automation", "update_automation", "delete_automation", "run_automation", "list_automation_runs",
        "read_automation_run", "list_questions", "answer_question", "skip_question", "save_hint",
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


@pytest.mark.db
async def test_the_conversation_creates_and_runs_with_no_identity_under_the_same_refusals_and_ceiling(
    app, pool, settings, monkeypatch
) -> None:
    app.state.pool = pool
    app.state.settings = settings.model_copy(update={"max_runs_per_day": 1})
    _calling_as(monkeypatch, None)
    conversation = app.state.conversation_mcp_server
    async with pool.acquire() as conn:
        await skills.save(conn, skill(), "operator")
    automation = {"skill": "psv-us100", "tools": ["WebFetch"]}

    with pytest.raises(ToolError, match="place_order"):
        await conversation.call_tool(
            "create_automation",
            {"name": "przeglad", "automation": {**automation, "tools": ["mcp__tc-trading__place_order"]}},
        )
    await conversation.call_tool("create_automation", {"name": "przeglad", "automation": automation})
    _, started = await conversation.call_tool("run_automation", {"name": "przeglad"})
    with pytest.raises(ToolError, match="daily ceiling"):
        await conversation.call_tool("run_automation", {"name": "przeglad"})
    with pytest.raises(ToolError, match="writer role"):
        await app.state.mcp_server.call_tool("save_automation", {"name": "inna", "automation": automation})

    async with pool.acquire() as conn:
        row, _ = await runs.read(conn, started["id"])
    assert row["source"] == "operator"


@pytest.mark.db
async def test_the_conversation_never_overwrites_or_deletes_a_version_it_has_not_read(app, pool, settings) -> None:
    app.state.pool, app.state.settings = pool, settings
    conversation = app.state.conversation_mcp_server
    async with pool.acquire() as conn:
        await skills.save(conn, skill(), "operator")
    automation = {"skill": "psv-us100", "tools": ["WebFetch"]}
    _, first = await conversation.call_tool("create_automation", {"name": "przeglad", "automation": automation})

    with pytest.raises(ToolError, match="already exists"):
        await conversation.call_tool("create_automation", {"name": "przeglad", "automation": automation})
    _, second = await conversation.call_tool(
        "update_automation",
        {"name": "przeglad", "automation": {**automation, "enabled": False}, "updated_at": first["updated_at"]},
    )
    for stale in (
        ("update_automation", {"name": "przeglad", "automation": automation, "updated_at": first["updated_at"]}),
        ("delete_automation", {"name": "przeglad", "updated_at": first["updated_at"]}),
    ):
        with pytest.raises(ToolError, match="read it again"):
            await conversation.call_tool(*stale)
    async with pool.acquire() as conn:
        assert (await automations.read(conn, "przeglad")).enabled is False

    await conversation.call_tool("delete_automation", {"name": "przeglad", "updated_at": second["updated_at"]})
    async with pool.acquire() as conn:
        with pytest.raises(automations.AutomationNotFound):
            await automations.read(conn, "przeglad")


@pytest.mark.db
async def test_the_conversation_reads_an_artifact_as_its_words_a_page_at_a_time(app, pool, settings) -> None:
    from automations.tools import TEXT_PAGE

    app.state.pool, app.state.settings = pool, settings
    page = "<style>body{color:red}</style><h1>PSV</h1><svg><text>25 100</text></svg><p>" + "x" * TEXT_PAGE + "</p>"
    async with pool.acquire() as conn:
        saved = await artifacts.save(conn, artifact(body=page), "agent", max_per_run=5)

    _, first = await app.state.conversation_mcp_server.call_tool("read_artifact", {"artifact_id": saved})
    _, rest_of_it = await app.state.conversation_mcp_server.call_tool(
        "read_artifact", {"artifact_id": saved, "offset": first["next_offset"]}
    )

    assert first["text"].startswith("PSV\n\n") and "color" not in first["text"] and "25 100" not in first["text"]
    assert len(first["text"]) == TEXT_PAGE and first["total_chars"] == TEXT_PAGE + 5
    assert rest_of_it["next_offset"] is None and first["text"] + rest_of_it["text"] == "PSV\n\n" + "x" * TEXT_PAGE
