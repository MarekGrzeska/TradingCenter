"""The conversation's routes, and the assembly of what they read — split out when the two modules became one process.
`teams/surface.py` is the twin of this file, and the two never import each other."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import asyncpg
from fastapi import FastAPI

from .claude_code import Relay
from .config import Settings
from .models_catalogue import ModelCatalogue
from .provider import ModelProvider
from .routers import chart, drawings, models, prompt, sessions, transcriptions, usage
from .transcription import Transcriber


@dataclass
class State:
    """What the conversation's routes read, under `app.state.agent`. A namespace rather than attributes
    straight on `app.state`: the other surface has a pool, a catalogue and a provider that are not these."""

    settings: Settings
    pool: asyncpg.Pool
    catalogue: ModelCatalogue
    provider: ModelProvider
    tool_server: Any
    # Holds a turn's background task for as long as it runs, so nothing collects it mid-generation just
    # because the request that started it ended.
    background_tasks: set = field(default_factory=set)
    # The turn running in each rozmowa, so the stop route can find the one the operator is looking at. In
    # this process and nowhere else, resting on one fact: this plan runs exactly one worker, on purpose.
    running_turns: dict[int, asyncio.Event] = field(default_factory=dict)
    # Who waits for Claude Code on the server, and whether its channel is there (`claude_code.py`).
    relay: Relay = field(default_factory=Relay)
    # Built from the settings unless a test hands one in with a fake transport.
    transcriber: Transcriber | None = None

    def __post_init__(self) -> None:
        if self.transcriber is None:
            self.transcriber = Transcriber(api_key=self.settings.openai_api_key, model=self.settings.transcribe_model)


def include(app: FastAPI) -> None:
    """Every route this surface publishes, at the paths it has always published them. None of them moved:
    where the two surfaces collided it is the other one that took a prefix."""
    app.include_router(models.router)
    app.include_router(sessions.router)
    app.include_router(usage.router)
    app.include_router(prompt.router)
    app.include_router(chart.router)
    app.include_router(drawings.router)
    app.include_router(transcriptions.router)
