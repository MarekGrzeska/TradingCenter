"""Data for the tests: a skill, an artifact, an identity a request carries, and a client over the package's REST."""

from __future__ import annotations

import base64
import json
from contextlib import asynccontextmanager

import httpx
from tc_runtime.caller_access import PRINCIPAL_HEADER

from automations.artifacts import ArtifactDraft, ChartDrawings
from automations.skills import SkillDraft


def skill(name: str = "psv-us100", skill_md: str = "# PSV\n\nRead the article.", **files: str) -> SkillDraft:
    return SkillDraft(name=name, description="Analiza PSV na US100", skill_md=skill_md, files=dict(files))


def artifact(
    collection: str = "psv-us100",
    body: str = "<h1>Analiza</h1><svg><rect/></svg>",
    drawings: tuple[int, ...] | None = None,
    run_id: int | None = None,
) -> ArtifactDraft:
    return ArtifactDraft(
        title="Analiza US100 8.12",
        kind="html",
        collection=collection,
        body=body,
        summary="poziomy z artykułu",
        source_url="https://comparic.pl/strategia-psv/",
        symbol="US100",
        chart_drawings=None if drawings is None else ChartDrawings(symbol="US100", ids=list(drawings)),
        run_id=run_id,
    )


def principal(application: str) -> str:
    """What `EdgeAuth` writes for a token issued to `application`."""
    blob = {"claims": [{"typ": "azp", "val": application}]}
    return base64.b64encode(json.dumps(blob).encode()).decode()


@asynccontextmanager
async def rest(app, pool, settings, application: str):
    """The package's REST as `application` reaches it, over the pool the test filled."""
    app.state.pool = pool
    app.state.settings = settings
    headers = {PRINCIPAL_HEADER.decode(): principal(application)}
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://automations", headers=headers) as client:
        yield client
