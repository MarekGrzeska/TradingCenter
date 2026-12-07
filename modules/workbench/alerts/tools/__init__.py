"""The tools this package serves at `/mcp`. Two read, one proposes a change and saves nothing, and four write rules as an
agent's (`changing`). The writing four are the conversation's and the operator's MCP client's; a team's surface is built
without them (`mcp_app.build_team_server`)."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import changing, proposing, reading
from ._shared import ToolContext


def register(mcp: FastMCP, ctx: ToolContext) -> None:
    reading.register(mcp, ctx)
    proposing.register(mcp, ctx)
    changing.register(mcp, ctx)
