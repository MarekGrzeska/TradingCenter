"""What this package announces as tools: its name, its instructions and which tools go on it. The conversation calls it
as a function in this process; the operator's own MCP client reaches the same server under `/mcp`
(`operator-mcp-access`, which reverses design D7 of `a-strategy-from-a-description`: its one reason was that no such
client existed)."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from starlette.types import ASGIApp
from tc_mcp_kit.mounted_server import MOUNT_PATH, ToolSurfaceAddress, tool_surface_session
from tc_mcp_kit.mounted_server import build_mcp_app as _mount
from tc_mcp_kit.mounted_server import build_server as _build

from . import tools
from .tools import ToolContext

__all__ = [
    "ALERT_TOOLS",
    "MOUNT_PATH",
    "TEAM_TOOLS",
    "ToolSurfaceAddress",
    "build_alert_server",
    "build_mcp_app",
    "build_server",
    "build_team_server",
    "tool_surface_session",
]

INSTRUCTIONS = (
    "The operator's trading strategies as documents, and backtests of them — research only, never an order. Read the "
    "language before writing a document, save revisions as you change one, and run a backtest when the operator asks."
)


# What a team may call (design D5): reading, and the engine's decision. Nothing that saves, drafts, queues or deletes —
# a schedule would spend the queue and the trial count on runs nobody asked for.
TEAM_TOOLS = frozenset({"list_strategies", "read_strategy", "strategy_signal"})

ALERT_TOOLS = frozenset({"formula_value"})

ALERT_INSTRUCTIONS = "A formula of the strategy language, computed now on the price still being built."

TEAM_INSTRUCTIONS = (
    "The operator's trading strategies, read-only, and what the backtest engine would do now for a revision — so a "
    "team trades the decision the backtest made, not its own reading of the rules."
)


def build_server(app, *, research_tools: bool = False) -> FastMCP:
    return _build(
        "strategies", INSTRUCTIONS, lambda mcp: tools.register(mcp, ToolContext(app=app), research_tools=research_tools)
    )


def build_mcp_app(app, *, research_tools: bool = False) -> tuple[FastMCP, ASGIApp]:
    """The streamable-http transport and the server behind it, to be mounted under `/mcp` — the surface the operator's
    clients and the runner reach, so the only one that may carry the research tools."""
    return _mount(build_server(app, research_tools=research_tools))


def _only(app, kept: frozenset[str]):
    def register(mcp: FastMCP) -> None:
        tools.register(mcp, ToolContext(app=app))
        # Private, as in `tc_mcp_kit.tool_schemas`: FastMCP has no public list of what is registered before serving.
        for name in [tool.name for tool in mcp._tool_manager.list_tools() if tool.name not in kept]:
            mcp.remove_tool(name)

    return register


def build_team_server(app) -> FastMCP:
    return _build("strategies", TEAM_INSTRUCTIONS, _only(app, TEAM_TOOLS))


def build_alert_server(app) -> FastMCP:
    """What a notification rule may read from this package: a formula's value, and no strategy — a strategy is not a
    value to watch, and its signal would run the engine at every look."""
    return _build("strategies", ALERT_INSTRUCTIONS, _only(app, ALERT_TOOLS))
