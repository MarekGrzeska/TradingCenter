"""What this package announces on its tool surface: its name, its instructions, and which tools go on it. The mounting is
`tc_mcp_kit.mounted_server`."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from starlette.types import ASGIApp
from tc_mcp_kit.mounted_server import (
    MOUNT_PATH,
    ToolSurfaceAddress,
    tool_surface_session,
)
from tc_mcp_kit.mounted_server import (
    build_mcp_app as _mount,
)
from tc_mcp_kit.mounted_server import (
    build_server as _build,
)

from . import tools
from .tools import ToolContext

__all__ = [
    "INSTRUCTIONS",
    "MOUNT_PATH",
    "TEAM_TOOLS",
    "ToolSurfaceAddress",
    "build_mcp_app",
    "build_server",
    "build_team_server",
    "tool_surface_session",
]

INSTRUCTIONS = (
    "The notification rules — what is watched, who is told, and what became of each time a rule went off — and the tools "
    "that write them. Write a rule only when the operator asked for it, and say what you saved: every write pushes the "
    "operator a note. A price against an indicator is a value rule over formula_value; a price against a level, zone or trend "
    "line drawn on the chart is one over drawing_distance, with the id list_chart_drawings gives. When the operator asks why an alert "
    "did not come, call alert_fires for that rule: a rule that is quiet because nothing happened and one that is quiet "
    "because the tool it reads was down, or because it was inside its cool-down, look the same until the history is read."
)

# What a team may call: reading, and a proposal that saves nothing. A team runs without the operator and reads text
# strangers wrote; a rule written there would outlive the run that an injected instruction steered.
TEAM_TOOLS = frozenset({"alert_rules", "alert_fires", "propose_alert_change"})

TEAM_INSTRUCTIONS = (
    "The operator's notification rules, read-only, and what a described change would make of one. A rule is written by "
    "the operator, never by a team."
)


def build_server(app) -> FastMCP:
    return _build("alerts", INSTRUCTIONS, lambda mcp: tools.register(mcp, ToolContext(app=app)))


def build_team_server(app) -> FastMCP:
    def register(mcp: FastMCP) -> None:
        tools.register(mcp, ToolContext(app=app))
        # Private, as in `tc_mcp_kit.tool_schemas`: FastMCP has no public list of what is registered before serving.
        for name in [tool.name for tool in mcp._tool_manager.list_tools() if tool.name not in TEAM_TOOLS]:
            mcp.remove_tool(name)

    return _build("alerts", TEAM_INSTRUCTIONS, register)


def build_mcp_app(app) -> tuple[FastMCP, ASGIApp]:
    """The streamable-http transport and the server behind it, to be mounted under `/mcp`."""
    return _mount(build_server(app))
