"""What this module announces on its tool surface: its name, its instructions, and which tools go
on it. A separate process until 19 August 2026 and a written-out copy of the mounting until this
change; the shape is `tc_mcp_kit.mounted_server` now, and what it lost was never a tool or a ceiling."""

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
    "ToolSurfaceAddress",
    "build_mcp_app",
    "build_server",
    "build_team_server",
    "tool_surface_session",
]

INSTRUCTIONS = (
    "Tools over this archive's candles and indicator catalogue. Every tool reads, except "
    "track_pairs, which starts collecting a pair when the operator asks for it. Stopping "
    "or deleting a pair happens in the terminal, never through this server."
)

TEAM_INSTRUCTIONS = (
    "Read-only tools over this archive's candles and indicator catalogue. Which pairs are "
    "collected is the operator's decision, taken in the terminal or the conversation."
)


def build_server(app) -> FastMCP:
    return _build("market-data", INSTRUCTIONS, lambda mcp: tools.register(mcp, ToolContext(app=app)))


def build_team_server(app) -> FastMCP:
    """What a team reads: everything but starting collection — a schedule would spend the provider's shared request
    budget on history fills nobody asked for (`market-data-tools`, "Zespoły nie rozpoczynają zbierania")."""

    def register(mcp: FastMCP) -> None:
        tools.register(mcp, ToolContext(app=app))
        for name in tools.WRITING_TOOLS:
            mcp.remove_tool(name)

    return _build("market-data", TEAM_INSTRUCTIONS, register)


def build_mcp_app(app) -> tuple[FastMCP, ASGIApp]:
    """The streamable-http transport and the server behind it, to be mounted under `/mcp`."""
    return _mount(build_server(app))
