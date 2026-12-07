"""The transcript — one row per turn, operator's and agent's alike. `_TOUCH_SESSION` lives here because
this is the only place that fires it: the first operator message is what gives a session its title."""

from __future__ import annotations

import asyncpg
from tc_runtime.db import Conn, fetch_one

from ..models import (
    Message,
    Role,
)
from .sessions import derive_title

_SELECT_MESSAGES = """
    SELECT id, session_id, role, content, model_id, prompt_version, incomplete, stopped,
           created_at
      FROM messages
     WHERE session_id = $1
     ORDER BY id
"""

_INSERT_MESSAGE = """
    INSERT INTO messages (session_id, role, content, model_id, prompt_version, incomplete,
                          stopped, relay)
    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
    RETURNING id, session_id, role, content, model_id, prompt_version, incomplete, stopped,
              created_at
"""

_TOUCH_SESSION = """
    UPDATE sessions SET last_active_at = now(), title = COALESCE(title, $2)
     WHERE id = $1
"""

def _message_from_row(row: asyncpg.Record) -> Message:
    data = dict(row)
    data["role"] = Role(data["role"])
    return Message(**data)

async def get_messages(conn: Conn, *, session_id: int) -> list[Message]:
    rows = await conn.fetch(_SELECT_MESSAGES, session_id)
    return [_message_from_row(row) for row in rows]


async def append_operator_message(
    conn: Conn, *, session_id: int, content: str, relay: str | None = None
) -> Message:
    """Written before the model is ever called, so what the operator typed survives a failed call. The
    title is set here if this is the first exchange, in the same transaction as the message. `relay="pending"`
    queues it for Claude Code on the server instead (`store/relay.py`)."""
    async with conn.transaction():
        row = await fetch_one(
            conn,
            _INSERT_MESSAGE,
            session_id,
            Role.OPERATOR.value,
            content,
            None,
            None,
            False,
            False,
            relay,
        )
        await conn.execute(_TOUCH_SESSION, session_id, derive_title(content))
    return _message_from_row(row)


async def append_agent_message(
    conn: Conn,
    *,
    session_id: int,
    content: str,
    model_id: str,
    prompt_version: str,
    incomplete: bool,
    stopped: bool = False,
) -> Message:
    """One row, however the turn ended. `stopped` is the operator's own ending — always alongside
    `incomplete`, never instead of it: a reader filtering on `incomplete` MUST NOT stop seeing it."""
    async with conn.transaction():
        row = await fetch_one(
            conn,
            _INSERT_MESSAGE,
            session_id,
            Role.AGENT.value,
            content,
            model_id,
            prompt_version,
            incomplete,
            stopped,
            None,
        )
        await conn.execute("UPDATE sessions SET last_active_at = now() WHERE id = $1", session_id)
    return _message_from_row(row)
