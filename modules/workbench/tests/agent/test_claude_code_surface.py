"""`/claude-code/mcp` (`agent-claude-code`): the channel of Claude Code on the server takes a message and answers it over
the wire, and an application off the tool callers' list is refused. The queue's rules are in `test_claude_code_relay.py`."""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace

import httpx
import pytest
from starlette.applications import Starlette
from starlette.routing import Mount

from agent import store
from agent.claude_code import CLAUDE_CODE_MODEL_ID, Relay
from workbench.claude_code_tools import create_surface, serving

pytestmark = pytest.mark.db

AGENT_APP = "vps-agent"
OPERATOR = "operator-oid"
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def _door(application: str) -> dict[str, str]:
    """What `EdgeAuth` writes after it checked a token delegated by the operator."""
    claims = {"claims": [{"typ": "azp", "val": application}]}
    return {
        "X-MS-CLIENT-PRINCIPAL": base64.b64encode(json.dumps(claims).encode()).decode(),
        "X-MS-CLIENT-PRINCIPAL-ID": OPERATOR,
    }


def _result(response: httpx.Response) -> dict:
    for line in response.text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[len("data: ") :])["result"]
    raise AssertionError(f"no SSE data frame in: {response.text[:200]}")


async def _calls(pool, application: str, *calls: tuple[str, dict]) -> list[httpx.Response]:
    surface = create_surface()
    host = Starlette(routes=[Mount("/claude-code", app=surface)])
    settings = SimpleNamespace(tool_caller_ids=frozenset({AGENT_APP}), require_authenticated_principal=True)
    answers: list[httpx.Response] = []
    async with (
        serving(surface, pool, Relay(), settings),  # type: ignore[arg-type]
        httpx.AsyncClient(transport=httpx.ASGITransport(app=host), base_url="https://api.example") as http,
    ):
        headers = {**MCP_HEADERS, **_door(application)}
        initialize = {
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
        }
        opened = await http.post("/claude-code/mcp", headers=headers, json=initialize)
        if opened.status_code != 200:
            return [opened]
        headers["mcp-session-id"] = opened.headers["mcp-session-id"]
        await http.post("/claude-code/mcp", headers=headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        for number, (name, arguments) in enumerate(calls, start=1):
            call = {"jsonrpc": "2.0", "id": number, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
            answers.append(await http.post("/claude-code/mcp", headers=headers, json=call))
    return answers


async def test_the_channel_takes_a_message_and_answers_it_over_the_wire(db, pool) -> None:
    session = await store.create_session(db, owner_principal=OPERATOR, model_id=CLAUDE_CODE_MODEL_ID)
    await store.append_operator_message(db, session_id=session.id, content="pozycje?", relay="pending")

    waited, replied = await _calls(
        pool,
        AGENT_APP,
        ("wait_for_operator_messages", {"wait_seconds": 0}),
        ("reply", {"session_id": session.id, "text": "brak otwartych", "final": True}),
    )

    taken = _result(waited)["structuredContent"]["messages"]
    assert [(m["session_id"], m["text"]) for m in taken] == [(session.id, "pozycje?")]
    assert _result(replied)["isError"] is False
    transcript = await store.get_messages(db, session_id=session.id)
    assert [(m.content, m.model_id) for m in transcript] == [("pozycje?", None), ("brak otwartych", CLAUDE_CODE_MODEL_ID)]


async def test_an_application_off_the_tool_callers_list_is_refused(pool) -> None:
    (answer,) = await _calls(pool, "terminal", ("wait_for_operator_messages", {"wait_seconds": 0}))

    assert answer.status_code == 403
