"""The tool surface: reading for every caller, writing for the desk alone — the agent on the server is refused by the
package whatever its client offers — and no tool that deletes."""

from __future__ import annotations

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from automations import roles, skills

from .builders import principal


async def test_no_tool_deletes_or_changes_what_exists(app) -> None:
    names = {tool.name for tool in await app.state.mcp_server.list_tools()}

    assert names == {"list_skills", "read_skill", "save_skill", "list_artifacts", "read_artifact", "save_artifact"}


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
