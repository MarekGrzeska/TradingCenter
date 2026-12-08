"""Sessions, their transcript, and the one route that starts a turn."""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from .. import store
from ..auth import PRINCIPAL_ID_HEADER, PRINCIPAL_NAME_HEADER, current_principal
from ..claude_code import (
    CLAUDE_CODE_MODEL_ID,
    PICKUP_TIMEOUT,
    REPLY_TIMEOUT_SECONDS,
    Relay,
    engine_of,
    is_claude_code,
)
from ..contract import (
    CreateSessionIn,
    MessageOut,
    PatchSessionIn,
    SendMessageIn,
    SessionOut,
    ToolCallOut,
)
from ..models_catalogue import ModelNotInCatalogue
from ..turn import Complete, Failed, Fragment, Stopped, ToolCalled, run_turn

log = logging.getLogger(__name__)

router = APIRouter()

# How often a silent stream gets a keep-alive comment. App Service drops a connection idle for 230s;
# well under half of that leaves room for a slow network hop on top of the timer.
_KEEPALIVE_SECONDS = 15


@router.post("/sessions", status_code=201)
async def create_session(
    body: CreateSessionIn, request: Request, owner: str = Depends(current_principal)
) -> SessionOut:
    if is_claude_code(body.model_id):
        model_id = CLAUDE_CODE_MODEL_ID
    else:
        try:
            model_id = request.app.state.agent.catalogue.resolve(body.model_id).id
        except ModelNotInCatalogue as err:
            raise HTTPException(422, detail=str(err)) from err
    async with request.app.state.agent.pool.acquire() as conn:
        session = await store.create_session(conn, owner_principal=owner, model_id=model_id)
    return SessionOut.from_session(session)


@router.get("/sessions")
async def list_sessions(request: Request, owner: str = Depends(current_principal)) -> list[SessionOut]:
    async with request.app.state.agent.pool.acquire() as conn:
        sessions = await store.list_sessions(conn, owner_principal=owner)
    return [SessionOut.from_session(s) for s in sessions]


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: int, request: Request, owner: str = Depends(current_principal)
) -> SessionOut:
    async with request.app.state.agent.pool.acquire() as conn:
        session = await store.get_session(conn, session_id=session_id, owner_principal=owner)
    # A foreign session reads exactly like a missing one — "Odmowa dostępu do cudzej sesji MUST być
    # nieodróżnialna od odpowiedzi o sesji nieistniejącej".
    if session is None:
        raise HTTPException(404, detail="no such session")
    return SessionOut.from_session(session)


@router.get("/sessions/{session_id}/messages")
async def get_messages(
    session_id: int, request: Request, owner: str = Depends(current_principal)
) -> list[MessageOut]:
    async with request.app.state.agent.pool.acquire() as conn:
        session = await store.get_session(conn, session_id=session_id, owner_principal=owner)
        if session is None:
            raise HTTPException(404, detail="no such session")
        messages = await store.get_messages(conn, session_id=session_id)
        calls = await store.get_session_tool_calls(conn, session_id=session_id)
    return [MessageOut.from_message(m, calls.get(m.id, ())) for m in messages]


@router.get("/sessions/{session_id}/unclaimed-tool-calls")
async def get_unclaimed_tool_calls(
    session_id: int, request: Request, owner: str = Depends(current_principal)
) -> list[ToolCallOut]:
    """The calls in this session that no reply ever claimed — sent, and never answered for by a turn that
    reached its own end. A route of its own rather than a field on the transcript, whose shape is a list.

    Empty for almost every session, and that is the point: a row here is the record of an order whose
    fate nobody knows."""
    async with request.app.state.agent.pool.acquire() as conn:
        session = await store.get_session(conn, session_id=session_id, owner_principal=owner)
        if session is None:
            raise HTTPException(404, detail="no such session")
        calls = await store.get_session_orphan_tool_calls(conn, session_id=session_id)
    return [ToolCallOut.from_tool_call(call) for call in calls]


_ENGINE_FIXED = {
    "api": "this conversation is held with a model of the API; start a new conversation for Claude Code",
    "claude_code": "this conversation is held with Claude Code; start a new conversation for a model of the API",
}


@router.patch("/sessions/{session_id}")
async def patch_session(
    session_id: int, body: PatchSessionIn, request: Request, owner: str = Depends(current_principal)
) -> SessionOut:
    if body.model_id is not None and not is_claude_code(body.model_id):
        try:
            request.app.state.agent.catalogue.get(body.model_id)
        except ModelNotInCatalogue as err:
            raise HTTPException(422, detail=str(err)) from err

    async with request.app.state.agent.pool.acquire() as conn:
        session = await store.get_session(conn, session_id=session_id, owner_principal=owner)
        if session is None:
            raise HTTPException(404, detail="no such session")
        if body.model_id is not None and engine_of(body.model_id) != engine_of(session.current_model_id):
            raise HTTPException(409, detail=_ENGINE_FIXED[engine_of(session.current_model_id)])
        # Both edits go through their own statement rather than one built by hand from whichever fields
        # arrived: a query assembled from a request body is the shape SQL injection arrives in.
        if body.model_id is not None:
            session = await store.set_session_model(
                conn, session_id=session_id, owner_principal=owner, model_id=body.model_id
            )
        if body.title is not None:
            session = await store.set_session_title(
                conn, session_id=session_id, owner_principal=owner, title=body.title
            )
    if session is None:
        raise HTTPException(404, detail="no such session")
    return SessionOut.from_session(session)


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(
    session_id: int, request: Request, owner: str = Depends(current_principal)
) -> None:
    """Removes the rozmowa from the operator's history. What it cost stays in the ledger —
    see `store.delete_session` for why that is not a compromise but the point."""
    async with request.app.state.agent.pool.acquire() as conn:
        removed = await store.delete_session(conn, session_id=session_id, owner_principal=owner)
    if not removed:
        raise HTTPException(404, detail="no such session")


def _operator_principal(request: Request) -> str | None:
    """Who this turn acts for, as the authenticator in front said it — not the bearer token, which needs a validator
    there is none of here. `None` where nothing authenticates, and the team tools then act carrying no identity."""
    identity = (
        request.headers.get(PRINCIPAL_ID_HEADER) or request.headers.get(PRINCIPAL_NAME_HEADER) or ""
    ).strip()
    return identity or None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: int, body: SendMessageIn, request: Request, owner: str = Depends(current_principal)
) -> StreamingResponse:
    pool = request.app.state.agent.pool
    async with pool.acquire() as conn:
        session = await store.get_session(conn, session_id=session_id, owner_principal=owner)
        if session is None:
            raise HTTPException(404, detail="no such session")
        if is_claude_code(session.current_model_id):
            message = await store.append_operator_message(
                conn, session_id=session_id, content=body.content, relay="pending"
            )
            return _claude_code_turn(request, session_id=session_id, message_id=message.id)
        # Written before the model is ever called: what the operator typed survives a call that never
        # answers.
        await store.append_operator_message(conn, session_id=session_id, content=body.content)

    model_entry = request.app.state.agent.catalogue.get(session.current_model_id)
    queue: asyncio.Queue = asyncio.Queue()
    # Set by the stop route, asked by the graph between one fragment and the next. Created here so the
    # route below has something to find before the turn has read its first chunk.
    stop = asyncio.Event()

    task = asyncio.create_task(
        run_turn(
            pool,
            session_id=session_id,
            model_entry=model_entry,
            provider=request.app.state.agent.provider,
            queue=queue,
            tool_server=request.app.state.agent.tool_server,
            chart=body.chart.to_snapshot() if body.chart is not None else None,
            strategy=body.strategy.to_view() if body.strategy is not None else None,
            # The operator's own identity, carried no further than the tool sources that act in their
            # name. Absent — local development — those tools act carrying no identity rather than refusing.
            operator_principal=_operator_principal(request),
            stop=stop,
        )
    )
    # A task with nothing referencing it is eligible for collection mid-run — kept here so it always
    # finishes, whether or not the stream below is still being read.
    background = request.app.state.agent.background_tasks
    background.add(task)
    task.add_done_callback(background.discard)

    # Findable by rozmowa for as long as it runs. A caller that starts a second turn anyway replaces the
    # entry, which is the honest answer: stop then ends the turn that is actually running.
    running = request.app.state.agent.running_turns
    running[session_id] = stop
    task.add_done_callback(lambda _: running.pop(session_id, None))

    def _close_stream_if_the_turn_died(finished: asyncio.Task) -> None:
        """A turn that raises before its own guard leaves nothing on the queue, and the stream then waits for an event
        that never comes. `run_turn` guards the model call; everything before it is outside that guard, and this covers it."""
        if finished.cancelled() or finished.exception() is None:
            return
        log.exception(
            "the turn task failed before it could report anything",
            exc_info=finished.exception(),
        )
        queue.put_nowait(Failed("the turn failed before it could answer"))

    task.add_done_callback(_close_stream_if_the_turn_died)

    async def event_stream():
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=_KEEPALIVE_SECONDS)
            except TimeoutError:
                yield ": ping\n\n"
                continue
            if isinstance(event, Fragment):
                yield _sse("fragment", {"text": event.text})
            elif isinstance(event, ToolCalled):
                # The same shape the transcript publishes for this call once it has a row, built from the
                # same contract model: the stream and a reload must end up holding the same thing.
                published = ToolCallOut.from_recorded(event.call, event.position)
                yield _sse("tool_call", published.model_dump(mode="json"))
            elif isinstance(event, Complete):
                yield _sse("complete", {"incomplete": event.incomplete})
                return
            elif isinstance(event, Failed):
                yield _sse("error", {"message": event.message})
                return
            elif isinstance(event, Stopped):
                # No payload: what there is to say is that the operator ended it, and the reply itself
                # arrives from the transcript like every other reply.
                yield _sse("stopped", {})
                return

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/sessions/{session_id}/stop", status_code=204)
async def stop_turn(
    session_id: int, request: Request, owner: str = Depends(current_principal)
) -> None:
    """Ends the turn running in this rozmowa, at the next boundary the graph reaches. `204` whether or not
    one was running: a stop arriving a moment late is a race, not a mistake.

    The rozmowa is read first, with the owner filter every other route uses, or the registry alone would
    tell a stranger whether somebody else's rozmowa is busy."""
    async with request.app.state.agent.pool.acquire() as conn:
        session = await store.get_session(conn, session_id=session_id, owner_principal=owner)
    if session is None:
        raise HTTPException(404, detail="no such session")

    stop = request.app.state.agent.running_turns.get(session_id)
    if stop is not None:
        stop.set()


NOT_CONNECTED = (
    "Claude Code na serwerze nie jest połączony — sesja agenta nie działa albo jej kanał nie wstał. "
    "Wiadomość została wycofana."
)
NOT_PICKED_UP = (
    "Claude Code na serwerze nie odebrał wiadomości w ciągu minuty — wiadomość została wycofana."
)
NO_FINAL_REPLY = (
    "Claude Code nie skończył odpowiedzi w ciągu 20 minut; jeśli odpowie później, odpowiedź pojawi się w rozmowie."
)


def _claude_code_turn(request: Request, *, session_id: int, message_id: int) -> StreamingResponse:
    """The same stream a turn of the API publishes, fed by the agent's replies: each one a `fragment`, the final one
    followed by `complete`. Nothing here is priced — the subscription has no rate per token."""
    state = request.app.state.agent
    relay: Relay = state.relay
    pool = state.pool
    replies = relay.subscribe(session_id)
    delivered = relay.watch_delivery(message_id)
    stop = asyncio.Event()
    state.running_turns[session_id] = stop
    connected = relay.connected()
    relay.queued()

    def finish() -> None:
        relay.unsubscribe(session_id, replies)
        relay.forget_delivery(message_id)
        if state.running_turns.get(session_id) is stop:
            del state.running_turns[session_id]

    async def withdrawn() -> bool:
        async with pool.acquire() as conn:
            return await store.expire_pending(conn, message_id=message_id)

    async def first(*events: asyncio.Event, timeout: float) -> None:
        waiters = [asyncio.ensure_future(event.wait()) for event in events]
        try:
            await asyncio.wait(waiters, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for waiter in waiters:
                waiter.cancel()

    async def event_stream():
        try:
            if not connected and await withdrawn():
                yield _sse("error", {"message": NOT_CONNECTED})
                return
            await first(delivered, stop, timeout=PICKUP_TIMEOUT.total_seconds())
            if not delivered.is_set() and await withdrawn():
                yield _sse("stopped", {}) if stop.is_set() else _sse("error", {"message": NOT_PICKED_UP})
                return

            loop = asyncio.get_running_loop()
            deadline = loop.time() + REPLY_TIMEOUT_SECONDS
            separator = ""
            while True:
                if stop.is_set():
                    yield _sse("stopped", {})
                    return
                remaining = deadline - loop.time()
                if remaining <= 0:
                    yield _sse("error", {"message": NO_FINAL_REPLY})
                    return
                getting = asyncio.ensure_future(replies.get())
                stopping = asyncio.ensure_future(stop.wait())
                done, _ = await asyncio.wait(
                    {getting, stopping},
                    timeout=min(_KEEPALIVE_SECONDS, remaining),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                stopping.cancel()
                if getting not in done:
                    getting.cancel()
                    yield ": ping\n\n"
                    continue
                reply = getting.result()
                yield _sse("fragment", {"text": separator + reply.text})
                separator = "\n\n"
                if reply.final:
                    yield _sse("complete", {"incomplete": False})
                    return
        finally:
            finish()

    return StreamingResponse(event_stream(), media_type="text/event-stream")
