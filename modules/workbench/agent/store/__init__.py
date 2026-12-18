"""The only door to this module's tables — asyncpg directly, no ORM, one module per table. The split fixed a real
defect rather than only shortening files: `usage` was written in one place and aggregated 250 lines further down."""

from __future__ import annotations

from ..models import MAX_NOTE_CHARS
from .chart_commands import chart_state_after, record_chart_command
from .drawings import (
    MAX_DRAWING_ID,
    MAX_DRAWINGS_PER_SYMBOL,
    add_drawings,
    count_drawings,
    delete_drawing,
    get_drawing,
    list_drawings,
    lock_drawing,
    remove_drawings,
    set_drawing_colors,
    set_drawing_notes,
    set_drawings_hidden,
    update_drawing,
)
from .messages import append_agent_message, append_operator_message, get_messages
from .prompt import create_prompt_revision, latest_prompt_revision
from .relay import ContextLine, TakenMessage, context_before, expire_pending, take_pending
from .sessions import (
    create_session,
    delete_session,
    derive_title,
    get_session,
    list_sessions,
    move_sessions_to_successors,
    set_session_model,
    set_session_title,
)
from .tool_calls import (
    attach_tool_calls_to_message,
    begin_tool_call,
    get_session_orphan_tool_calls,
    get_session_tool_calls,
    get_tool_calls,
    record_tool_calls,
    settle_tool_call,
)
from .usage import (
    record_usage,
    usage_by_day,
    usage_by_model,
    usage_by_session,
    usage_total_cost,
)

__all__ = [
    "MAX_DRAWINGS_PER_SYMBOL",
    "MAX_DRAWING_ID",
    "MAX_NOTE_CHARS",
    "ContextLine",
    "TakenMessage",
    "add_drawings",
    "append_agent_message",
    "append_operator_message",
    "attach_tool_calls_to_message",
    "begin_tool_call",
    "chart_state_after",
    "context_before",
    "count_drawings",
    "create_prompt_revision",
    "create_session",
    "delete_drawing",
    "delete_session",
    "derive_title",
    "expire_pending",
    "get_drawing",
    "get_messages",
    "get_session",
    "get_session_orphan_tool_calls",
    "get_session_tool_calls",
    "get_tool_calls",
    "latest_prompt_revision",
    "list_drawings",
    "list_sessions",
    "lock_drawing",
    "move_sessions_to_successors",
    "record_chart_command",
    "record_tool_calls",
    "record_usage",
    "remove_drawings",
    "set_drawing_colors",
    "set_drawing_notes",
    "set_drawings_hidden",
    "set_session_model",
    "set_session_title",
    "settle_tool_call",
    "take_pending",
    "update_drawing",
    "usage_by_day",
    "usage_by_model",
    "usage_by_session",
    "usage_total_cost",
]
