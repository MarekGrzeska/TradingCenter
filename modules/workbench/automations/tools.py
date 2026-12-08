"""The tool surface under `/mcp`, for the operator's MCP clients — at the desk and, for reading, the agent on the server.
Reading is anybody's; saving a skill or an artifact outside a run is a writer's (`roles.py`). Nothing here deletes or
changes what exists: the next save is the next revision or the next artifact."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from . import artifacts, skills
from .contract import (
    ArtifactBodyOut,
    ArtifactSavedOut,
    ArtifactsOut,
    SkillRevisionOut,
    SkillSavedOut,
    SkillsOut,
    artifact,
    artifact_page,
    skill_item,
    skill_revision,
)
from .roles import Role, require_in_tool

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)
# A revision is the next row and an artifact a new one; neither destroys anything.
WRITES = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False)

SAVE_SKILL = (
    "Saves a skill as its next revision: the whole of SKILL.md and its text files by relative path. A save identical to "
    "the newest revision creates none and answers with it. Only the operator's clients at the desk may save."
)
SAVE_ARTIFACT = (
    "Saves a document as a new artifact, browsable in the terminal and the iPhone app. kind=html must be self-contained "
    "and inert: no script, event handler, javascript: link, frame or form, and nothing loaded from the network — embed "
    "images as data: or inline SVG; <a href> links to http(s) are fine. At most 2 MB. Every reason a save is refused "
    "comes back with its line and column. chart_drawings lists the chart drawings made with it, so the next run can "
    "remove exactly those."
)


class ChartDrawingsIn(BaseModel):
    symbol: str
    ids: list[int] = Field(description="the ids draw_on_chart answered with")


@dataclass(frozen=True)
class ToolContext:
    """Read when a tool is called: the lifespan fills `app.state` after the server was built."""

    app: object

    @property
    def state(self):
        return self.app.state  # pyright: ignore[reportAttributeAccessIssue]


def _refusal(detail: str, reasons: list[str]) -> ToolError:
    return ToolError(detail + ":\n- " + "\n- ".join(reasons))


def register(mcp: FastMCP, ctx: ToolContext) -> None:
    @mcp.tool(name="list_skills", description="Every skill with its newest revision, author and size.",
              annotations=READ_ONLY)
    async def list_skills() -> SkillsOut:
        async with ctx.state.pool.acquire() as conn:
            return SkillsOut(skills=[skill_item(row) for row in await skills.listing(conn)])

    @mcp.tool(name="read_skill", description="One revision of a skill, whole — the newest unless `revision` is given.",
              annotations=READ_ONLY)
    async def read_skill(name: str, revision: int | None = None) -> SkillRevisionOut:
        async with ctx.state.pool.acquire() as conn:
            try:
                return skill_revision(await skills.read(conn, name, revision))
            except skills.SkillNotFound as err:
                raise ToolError(f"no such skill: {err}") from None

    @mcp.tool(name="save_skill", description=SAVE_SKILL, annotations=WRITES)
    async def save_skill(
        name: str, description: str, skill_md: str, files: dict[str, str] | None = None
    ) -> SkillSavedOut:
        require_in_tool(ctx.state.settings, Role.WRITER)
        draft = skills.SkillDraft(name=name, description=description, skill_md=skill_md, files=files or {})
        async with ctx.state.pool.acquire() as conn:
            try:
                saved = await skills.save(conn, draft, "agent")
            except skills.SkillRefused as err:
                raise _refusal(f"the skill {name} was not saved", err.reasons) from None
        return SkillSavedOut(name=name, revision=saved.revision, created=saved.created)

    @mcp.tool(
        name="list_artifacts",
        description=(
            "Artifacts, newest first, without bodies. collection narrows to one (a skill's name, usually); limit=1 gives "
            "the newest of it, with the chart drawings its run left."
        ),
        annotations=READ_ONLY,
    )
    async def list_artifacts(collection: str | None = None, limit: int = 20, before: int | None = None) -> ArtifactsOut:
        async with ctx.state.pool.acquire() as conn:
            found = await artifacts.listing(conn, collection=collection, before=before, limit=limit)
        return artifact_page(found, limit)

    @mcp.tool(name="read_artifact", description="One artifact: its description and its whole body.",
              annotations=READ_ONLY)
    async def read_artifact(artifact_id: int) -> ArtifactBodyOut:
        async with ctx.state.pool.acquire() as conn:
            try:
                description, body = await artifacts.read(conn, artifact_id)
            except artifacts.ArtifactNotFound:
                raise ToolError(f"the artifact {artifact_id} does not exist") from None
        return ArtifactBodyOut(artifact=artifact(description), body=body)

    @mcp.tool(name="save_artifact", description=SAVE_ARTIFACT, annotations=WRITES)
    async def save_artifact(
        title: str,
        kind: Literal["html", "markdown"],
        collection: str,
        body: str,
        summary: str = "",
        source_url: str | None = None,
        symbol: str | None = None,
        chart_drawings: ChartDrawingsIn | None = None,
    ) -> ArtifactSavedOut:
        require_in_tool(ctx.state.settings, Role.WRITER)
        draft = artifacts.ArtifactDraft(
            title=title,
            kind=kind,
            collection=collection,
            body=body,
            summary=summary,
            source_url=source_url,
            symbol=symbol,
            chart_drawings=(
                None
                if chart_drawings is None
                else artifacts.ChartDrawings(symbol=chart_drawings.symbol, ids=chart_drawings.ids)
            ),
        )
        async with ctx.state.pool.acquire() as conn:
            try:
                saved = await artifacts.save(
                    conn, draft, "agent", max_per_run=ctx.state.settings.max_artifacts_per_run
                )
            except artifacts.ArtifactRefused as err:
                raise _refusal("the artifact was not saved", err.reasons) from None
        return ArtifactSavedOut(id=saved, title=title.strip(), size_bytes=len(body.encode("utf-8")))
