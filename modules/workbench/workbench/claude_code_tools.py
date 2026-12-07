"""The channel of Claude Code on the server, under `/claude-code/mcp` (`agent-claude-code`): it waits here for what the
operator wrote in the conversation's Claude Code mode and answers with `reply`. Behind the record of tool callers — the
agent's own application among them — and never on the root's REST, which the terminal reaches."""

from __future__ import annotations

import asyncpg
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from starlette.applications import Starlette
from tc_mcp_kit.mounted_server import build_server
from tc_mcp_kit.tool_call import request_header
from tc_runtime.auth import PRINCIPAL_ID_HEADER, PRINCIPAL_NAME_HEADER, UNAUTHENTICATED

from agent import claude_code
from agent.claude_code import OperatorMessagesOut, Relay, ReplyRefused

from . import tool_surface
from .config import Settings

INSTRUCTIONS = (
    "The operator's messages written to Claude Code in the terminal or the iPhone app, and the way back. Wait for them "
    "with wait_for_operator_messages; answer each one with reply, to its session_id, final=true on the last part."
)

WAIT_DESCRIPTION = (
    "Waits up to wait_seconds (at most 25) for messages the operator wrote to Claude Code in a conversation of the "
    "terminal or the iPhone app, and returns them — each once, never again. Empty when none arrived in time. A message "
    "whose conversation was held with another model before carries that conversation in `context`."
)
REPLY_DESCRIPTION = (
    "Answers the operator in the conversation `session_id` of the terminal or the iPhone app. final=true on the last "
    "part of an answer (the operator's screen stops waiting then); final=false for a part with more to follow."
)


def build_claude_code_server(pool: asyncpg.Pool, relay: Relay, *, principal_required: bool) -> FastMCP:
    def owner() -> str:
        identity = (request_header(PRINCIPAL_ID_HEADER) or request_header(PRINCIPAL_NAME_HEADER) or "").strip()
        if identity:
            return identity
        if principal_required:
            raise ToolError("not authenticated: the token names no person")
        return UNAUTHENTICATED

    def register(mcp: FastMCP) -> None:
        @mcp.tool(
            name="wait_for_operator_messages",
            description=WAIT_DESCRIPTION,
            annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False),
        )
        async def wait_for_operator_messages(wait_seconds: float = 25) -> OperatorMessagesOut:
            return await claude_code.wait_for_operator_messages(
                pool, relay, owner_principal=owner(), wait_seconds=wait_seconds
            )

        @mcp.tool(
            name="reply",
            description=REPLY_DESCRIPTION,
            annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False),
        )
        async def reply(session_id: int, text: str, final: bool = True) -> str:
            try:
                message_id = await claude_code.reply(
                    pool, relay, owner_principal=owner(), session_id=session_id, text=text, final=final
                )
            except ReplyRefused as err:
                raise ToolError(str(err)) from None
            return f"in conversation {session_id} as message {message_id}"

    return build_server("claude-code", INSTRUCTIONS, register)


def create_surface() -> Starlette:
    """Mounted at import, under `/claude-code`."""
    return tool_surface.create_surface("the Claude Code channel is still starting")


def serving(surface: Starlette, pool: asyncpg.Pool, relay: Relay, settings: Settings):
    server = build_claude_code_server(pool, relay, principal_required=settings.require_authenticated_principal)
    return tool_surface.serving(surface, server, settings)
