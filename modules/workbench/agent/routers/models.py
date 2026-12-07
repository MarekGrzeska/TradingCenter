"""`GET /models` — the catalogue a wybierak is built from, and Claude Code on the server after it: last, so a client
that takes the first entry as its default still starts on a model of the API."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..contract import ModelOut

router = APIRouter()


@router.get("/models")
async def list_models(request: Request) -> list[ModelOut]:
    state = request.app.state.agent
    entries = state.catalogue.entries()
    cost_rank = max((entry.cost_rank for entry in entries), default=0) + 1
    return [
        *(ModelOut.from_entry(entry) for entry in entries),
        ModelOut.claude_code(cost_rank=cost_rank, available=state.relay.connected()),
    ]
