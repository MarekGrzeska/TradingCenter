"""The queue of operator messages sent to Claude Code on the server (`agent-claude-code`). `messages.relay` is the whole
state: `pending` until the channel takes it, `delivered` in the statement that hands it over, `expired` when nobody
took it in time. A message is handed over at most once — twice would be an order sent twice."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from tc_runtime.db import Conn

from ..models import Role

# Expired in the same breath as the take: a message the stream gave up on, or one sent while nobody was reading it,
# must not reach a session that comes back an hour later.
_EXPIRE_STALE = """
    UPDATE messages SET relay = 'expired'
     WHERE relay = 'pending' AND created_at <= now() - $1::interval
"""

_TAKE_PENDING = """
    UPDATE messages m SET relay = 'delivered'
      FROM sessions s
     WHERE m.relay = 'pending'
       AND m.session_id = s.id
       AND s.owner_principal = $1
       AND s.deleted_at IS NULL
    RETURNING m.id, m.session_id, m.content, m.created_at, s.title
"""

_EXPIRE_ONE = """
    UPDATE messages SET relay = 'expired'
     WHERE id = $1 AND relay = 'pending'
    RETURNING id
"""

_RECENT_BEFORE = """
    SELECT role, content, model_id
      FROM messages
     WHERE session_id = $1 AND id < $2
     ORDER BY id DESC
     LIMIT $3
"""


@dataclass(frozen=True)
class TakenMessage:
    id: int
    session_id: int
    content: str
    created_at: datetime
    session_title: str | None


@dataclass(frozen=True)
class ContextLine:
    role: str
    content: str


async def take_pending(conn: Conn, *, owner_principal: str, pickup_window: timedelta) -> list[TakenMessage]:
    async with conn.transaction():
        await conn.execute(_EXPIRE_STALE, pickup_window)
        rows = await conn.fetch(_TAKE_PENDING, owner_principal)
    taken = [
        TakenMessage(
            id=row["id"],
            session_id=row["session_id"],
            content=row["content"],
            created_at=row["created_at"],
            session_title=row["title"],
        )
        for row in rows
    ]
    return sorted(taken, key=lambda message: message.id)


async def expire_pending(conn: Conn, *, message_id: int) -> bool:
    """False when the channel took it first: the caller then waits for the reply after all."""
    return await conn.fetchrow(_EXPIRE_ONE, message_id) is not None


async def context_before(
    conn: Conn, *, session_id: int, message_id: int, agent_model_id: str, limit: int, max_chars: int
) -> list[ContextLine]:
    """The conversation so far, oldest first, when its last reply came from someone other than `agent_model_id` —
    empty when that agent already saw it, or when there is nothing before."""
    rows = await conn.fetch(_RECENT_BEFORE, session_id, message_id, limit)
    last_reply = next((row for row in rows if row["role"] == Role.AGENT.value), None)
    if last_reply is None or last_reply["model_id"] == agent_model_id:
        return []
    return [
        ContextLine(role=row["role"], content=_cut(row["content"], max_chars)) for row in reversed(rows)
    ]


def _cut(text: str, max_chars: int) -> str:
    return text if len(text) <= max_chars else text[: max_chars - 1] + "…"
