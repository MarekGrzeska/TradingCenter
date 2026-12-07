"""Claude Code on the server as a mode of the conversation (`agent-claude-code`): the queue its channel takes from, at
the lowest layer that holds each rule. The route's stream is in `test_sessions_router.py`, the door in
`test_claude_code_surface.py`."""

from __future__ import annotations

import pytest

from agent import claude_code, store
from agent.claude_code import CLAUDE_CODE_MODEL_ID, Relay, ReplyRefused

pytestmark = pytest.mark.db


async def _claude_session(db, owner: str = "op-1") -> int:
    session = await store.create_session(db, owner_principal=owner, model_id=CLAUDE_CODE_MODEL_ID)
    return session.id


async def _queue(db, session_id: int, text: str) -> int:
    message = await store.append_operator_message(db, session_id=session_id, content=text, relay="pending")
    return message.id


async def test_the_channel_takes_only_its_operators_messages_and_each_once(db, pool) -> None:
    mine = await _queue(db, await _claude_session(db, "op-1"), "pozycje?")
    await _queue(db, await _claude_session(db, "op-2"), "not yours")
    relay = Relay()

    first = await claude_code.wait_for_operator_messages(pool, relay, owner_principal="op-1", wait_seconds=0)
    again = await claude_code.wait_for_operator_messages(pool, relay, owner_principal="op-1", wait_seconds=0)

    assert [(m.message_id, m.text) for m in first.messages] == [(mine, "pozycje?")]
    assert again.messages == []
    assert relay.connected()


async def test_a_message_nobody_took_in_time_is_never_delivered(db, pool) -> None:
    message_id = await _queue(db, await _claude_session(db), "stale")
    await db.execute("UPDATE messages SET created_at = now() - interval '2 minutes' WHERE id = $1", message_id)

    taken = await claude_code.wait_for_operator_messages(pool, Relay(), owner_principal="op-1", wait_seconds=0)

    assert taken.messages == []
    assert await db.fetchval("SELECT relay FROM messages WHERE id = $1", message_id) == "expired"


async def test_a_conversation_switched_from_the_api_carries_its_history_once(db, pool) -> None:
    session = await store.create_session(db, owner_principal="op-1", model_id="gpt-6-luna")
    await store.append_operator_message(db, session_id=session.id, content="co z US100?")
    await store.append_agent_message(
        db, session_id=session.id, content="rośnie", model_id="gpt-6-luna", prompt_version="v1", incomplete=False
    )
    await _queue(db, session.id, "sprawdź newsy")
    relay = Relay()

    (switched,) = (await claude_code.wait_for_operator_messages(pool, relay, owner_principal="op-1", wait_seconds=0)).messages
    await claude_code.reply(pool, relay, owner_principal="op-1", session_id=session.id, text="nic nowego", final=True)
    await _queue(db, session.id, "a teraz?")
    (following,) = (await claude_code.wait_for_operator_messages(pool, relay, owner_principal="op-1", wait_seconds=0)).messages

    assert [(line.role, line.text) for line in switched.context] == [("operator", "co z US100?"), ("agent", "rośnie")]
    assert following.context == []


async def test_a_reply_to_a_foreign_session_reads_like_a_missing_one(db, pool) -> None:
    foreign = await _claude_session(db, "op-2")

    with pytest.raises(ReplyRefused) as refused:
        await claude_code.reply(pool, Relay(), owner_principal="op-1", session_id=foreign, text="hi", final=True)

    assert str(refused.value) == f"no conversation {foreign}"
    assert await store.get_messages(db, session_id=foreign) == []


def test_the_channel_is_away_once_it_stops_asking() -> None:
    now = [0.0]
    relay = Relay(clock=lambda: now[0])
    assert not relay.connected()

    relay.seen()
    now[0] = claude_code.PRESENCE_WINDOW_SECONDS + 1

    assert not relay.connected()
