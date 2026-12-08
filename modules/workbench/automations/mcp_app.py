"""What this package announces as tools: everything under `/mcp`, and a narrower server for the conversation that is
mounted nowhere — no address reaches it, so its writes need no role (`automations-in-the-app`, design 1)."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from starlette.types import ASGIApp
from tc_mcp_kit.mounted_server import MOUNT_PATH, ToolSurfaceAddress, tool_surface_session
from tc_mcp_kit.mounted_server import build_mcp_app as _mount
from tc_mcp_kit.mounted_server import build_server as _build

from . import tools
from .tools import ToolContext

__all__ = [
    "MOUNT_PATH", "ToolSurfaceAddress", "build_conversation_server", "build_mcp_app", "build_server",
    "tool_surface_session",
]

INSTRUCTIONS = (
    "The operator's skills — guidelines Claude Code follows, kept as immutable revisions — and the artifacts that work "
    "left behind: documents browsable in the terminal and the iPhone app. Read freely; save a skill only when the "
    "operator asks; an artifact is never changed, the next save is a new one."
)


def build_server(app) -> FastMCP:
    return _build("automations", INSTRUCTIONS, lambda mcp: tools.register(mcp, ToolContext(app=app)))


CONVERSATION_INSTRUCTIONS = (
    "The operator's artifacts — analyses and reports that automations and Claude Code saved — and the automations that "
    "make them. Search artifacts before answering about an analysis; when you show one, give its title and the link "
    "tradingcenter://artifacts/<id>. Write or run an automation only when the operator asks, and say what you did."
)


def build_conversation_server(app) -> FastMCP:
    return _build(
        "automations", CONVERSATION_INSTRUCTIONS, lambda mcp: tools.register_for_conversation(mcp, ToolContext(app=app))
    )


def build_mcp_app(app) -> tuple[FastMCP, ASGIApp]:
    return _mount(build_server(app))
