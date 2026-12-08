"""Claude Code on the server as a mode of the conversation (`agent-claude-code`). A session whose model is
`CLAUDE_CODE_MODEL_ID` sends nothing to OpenAI: its operator messages wait in `messages.relay` for the agent's channel,
which takes them through `/claude-code/mcp` and answers with `reply`. The database says what was delivered; `Relay`
only wakes whoever is waiting, in this one process (one worker, like `running_turns`)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal

import asyncpg
from pydantic import BaseModel

from . import store

CLAUDE_CODE_MODEL_ID = "claude-code"
CLAUDE_CODE_DISPLAY_NAME = "Claude Code · serwer"

# The channel asks at least every `WAIT_CEILING`; three missed asks and it is not there.
PRESENCE_WINDOW_SECONDS = 90.0
PICKUP_TIMEOUT = timedelta(seconds=60)
# A whole piece of work by the agent — web, tools, an article — not one model call.
REPLY_TIMEOUT_SECONDS = 20 * 60
WAIT_CEILING_SECONDS = 25.0
CONTEXT_MESSAGES = 10
CONTEXT_MAX_CHARS = 2_000
REPLY_MAX_CHARS = 100_000


Engine = Literal["api", "claude_code"]


def is_claude_code(model_id: str | None) -> bool:
    return model_id == CLAUDE_CODE_MODEL_ID


def engine_of(model_id: str | None) -> Engine:
    """A conversation keeps the engine it was started on: the two agents do not share a transcript's context."""
    return "claude_code" if is_claude_code(model_id) else "api"


@dataclass(frozen=True)
class Reply:
    text: str
    final: bool


@dataclass
class Relay:
    """Wake-ups between the send route, the channel's long wait and its replies. Holds no message: losing it (a
    restart) loses only who was waiting, and the stream's own timeout already answers for that."""

    clock: Callable[[], float] = time.monotonic
    _inbox: asyncio.Event = field(default_factory=asyncio.Event)
    _deliveries: dict[int, asyncio.Event] = field(default_factory=dict)
    _replies: dict[int, set[asyncio.Queue[Reply]]] = field(default_factory=dict)
    _last_seen: float | None = None

    def seen(self) -> None:
        self._last_seen = self.clock()

    def connected(self) -> bool:
        return self._last_seen is not None and self.clock() - self._last_seen <= PRESENCE_WINDOW_SECONDS

    def inbox_signal(self) -> asyncio.Event:
        """Taken *before* the channel reads the queue, so a message queued between the read and the wait still wakes it."""
        return self._inbox

    def queued(self) -> None:
        signal, self._inbox = self._inbox, asyncio.Event()
        signal.set()

    def watch_delivery(self, message_id: int) -> asyncio.Event:
        return self._deliveries.setdefault(message_id, asyncio.Event())

    def delivered(self, message_ids: list[int]) -> None:
        for message_id in message_ids:
            event = self._deliveries.get(message_id)
            if event is not None:
                event.set()

    def forget_delivery(self, message_id: int) -> None:
        self._deliveries.pop(message_id, None)

    def subscribe(self, session_id: int) -> asyncio.Queue[Reply]:
        queue: asyncio.Queue[Reply] = asyncio.Queue()
        self._replies.setdefault(session_id, set()).add(queue)
        return queue

    def unsubscribe(self, session_id: int, queue: asyncio.Queue[Reply]) -> None:
        listeners = self._replies.get(session_id)
        if listeners is None:
            return
        listeners.discard(queue)
        if not listeners:
            del self._replies[session_id]

    def publish(self, session_id: int, reply: Reply) -> None:
        for queue in self._replies.get(session_id, ()):
            queue.put_nowait(reply)


class ContextLineOut(BaseModel):
    role: str
    text: str


class OperatorMessageOut(BaseModel):
    message_id: int
    session_id: int
    session_title: str | None
    text: str
    sent_at: datetime
    # The conversation before this message, when its last reply came from a model of the API rather than from Claude Code.
    context: list[ContextLineOut]


class OperatorMessagesOut(BaseModel):
    messages: list[OperatorMessageOut]


class ReplyRefused(ValueError):
    """Said to the channel as it is: a session that does not exist and one that is not the caller's read the same."""


async def wait_for_operator_messages(
    pool: asyncpg.Pool, relay: Relay, *, owner_principal: str, wait_seconds: float
) -> OperatorMessagesOut:
    relay.seen()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max(0.0, min(wait_seconds, WAIT_CEILING_SECONDS))
    try:
        while True:
            signal = relay.inbox_signal()
            async with pool.acquire() as conn:
                taken = await store.take_pending(
                    conn, owner_principal=owner_principal, pickup_window=PICKUP_TIMEOUT
                )
                if taken:
                    relay.delivered([message.id for message in taken])
                    return OperatorMessagesOut(messages=[await _with_context(conn, message) for message in taken])
            remaining = deadline - loop.time()
            if remaining <= 0:
                return OperatorMessagesOut(messages=[])
            try:
                await asyncio.wait_for(signal.wait(), timeout=remaining)
            except TimeoutError:
                pass
    finally:
        relay.seen()


async def _with_context(conn, message: store.TakenMessage) -> OperatorMessageOut:
    context = await store.context_before(
        conn,
        session_id=message.session_id,
        message_id=message.id,
        agent_model_id=CLAUDE_CODE_MODEL_ID,
        limit=CONTEXT_MESSAGES,
        max_chars=CONTEXT_MAX_CHARS,
    )
    return OperatorMessageOut(
        message_id=message.id,
        session_id=message.session_id,
        session_title=message.session_title,
        text=message.content,
        sent_at=message.created_at,
        context=[ContextLineOut(role=line.role, text=line.content) for line in context],
    )


async def reply(
    pool: asyncpg.Pool, relay: Relay, *, owner_principal: str, session_id: int, text: str, final: bool
) -> int:
    """The agent's answer, in the transcript first and only then to whoever is reading the stream."""
    if not text.strip():
        raise ReplyRefused("the reply is empty")
    if len(text) > REPLY_MAX_CHARS:
        raise ReplyRefused(f"the reply is longer than {REPLY_MAX_CHARS} characters; split it into several")
    async with pool.acquire() as conn:
        session = await store.get_session(conn, session_id=session_id, owner_principal=owner_principal)
        if session is None:
            raise ReplyRefused(f"no conversation {session_id}")
        message = await store.append_agent_message(
            conn,
            session_id=session_id,
            content=text,
            model_id=CLAUDE_CODE_MODEL_ID,
            prompt_version=CLAUDE_CODE_MODEL_ID,
            incomplete=False,
        )
    relay.publish(session_id, Reply(text=text, final=final))
    return message.id
