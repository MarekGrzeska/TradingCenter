"""The shapes this package answers with, over REST and as tools. A refusal names every reason, never a database error."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from . import artifacts, skills


class RefusalOut(BaseModel):
    detail: str
    reasons: list[str] = Field(description="every reason, each naming the field or the file it is about")


class HealthOut(BaseModel):
    database: Literal["reachable"]


class SkillItemOut(BaseModel):
    name: str
    description: str
    latest_revision: int
    author: Literal["operator", "agent"] = Field(description="who saved the latest revision")
    changed_at: datetime = Field(description="when the latest revision was saved")
    size_bytes: int
    files: int = Field(description="files beside SKILL.md in the latest revision")
    used_by: list[str] = Field(description="the automations that name this skill; while any does, it cannot be deleted")


class SkillsOut(BaseModel):
    skills: list[SkillItemOut]


class SkillFileOut(BaseModel):
    path: str
    content: str


class SkillRevisionOut(BaseModel):
    name: str
    description: str
    revision: int
    skill_md: str
    files: list[SkillFileOut]
    author: Literal["operator", "agent"]
    created_at: datetime
    size_bytes: int


class SkillRevisionLineOut(BaseModel):
    revision: int
    author: Literal["operator", "agent"]
    created_at: datetime
    size_bytes: int


class SkillRevisionsOut(BaseModel):
    name: str
    revisions: list[SkillRevisionLineOut] = Field(description="newest first")


class SkillIn(BaseModel):
    description: str = Field(description="when to use the skill; also what a list shows")
    skill_md: str = Field(description="the whole of SKILL.md")
    files: dict[str, str] = Field(default_factory=dict, description="text files beside SKILL.md, by relative path")


class SkillSavedOut(BaseModel):
    name: str
    revision: int
    created: bool = Field(description="false when nothing changed and the answer is the revision that already existed")


class ChartDrawingsOut(BaseModel):
    symbol: str
    ids: list[int] = Field(description="the drawings this artifact's run left on the chart of `symbol`")


class ArtifactOut(BaseModel):
    id: int
    title: str
    kind: Literal["html", "markdown"]
    collection: str
    summary: str
    source_url: str | None
    symbol: str | None
    chart_drawings: ChartDrawingsOut | None
    author: Literal["run", "agent", "operator"]
    run_id: int | None
    automation: str | None = Field(description="the automation whose run saved it, while that run exists")
    size_bytes: int
    created_at: datetime


class ArtifactsOut(BaseModel):
    artifacts: list[ArtifactOut] = Field(description="newest first, no body")
    next_before: int | None = Field(description="pass as `before` for the next page; null on the last one")


class ArtifactBodyOut(BaseModel):
    """The body as data: a client renders it in a frame of its own, never as a page served from this origin."""

    artifact: ArtifactOut
    body: str


class CollectionOut(BaseModel):
    collection: str
    artifacts: int
    latest: datetime


class CollectionsOut(BaseModel):
    collections: list[CollectionOut]


class ArtifactSavedOut(BaseModel):
    id: int
    title: str
    size_bytes: int


def skill_item(row) -> SkillItemOut:
    return SkillItemOut(
        name=row["name"],
        description=row["description"],
        latest_revision=row["latest_revision"],
        author=row["author"],
        changed_at=row["created_at"],
        size_bytes=row["size_bytes"],
        files=row["files"],
        used_by=list(row["used_by"] or []),
    )


def skill_revision(revision: skills.Revision) -> SkillRevisionOut:
    return SkillRevisionOut(
        name=revision.name,
        description=revision.description,
        revision=revision.n,
        skill_md=revision.skill_md,
        files=[SkillFileOut(path=p, content=c) for p, c in revision.files.items()],
        author=revision.author,  # pyright: ignore[reportArgumentType]
        created_at=revision.created_at,
        size_bytes=revision.size_bytes,
    )


def artifact(description: artifacts.Description) -> ArtifactOut:
    drawings = description.chart_drawings
    return ArtifactOut(
        id=description.id,
        title=description.title,
        kind=description.kind,  # pyright: ignore[reportArgumentType]
        collection=description.collection,
        summary=description.summary,
        source_url=description.source_url,
        symbol=description.symbol,
        chart_drawings=None if drawings is None else ChartDrawingsOut(symbol=drawings.symbol, ids=drawings.ids),
        author=description.author,  # pyright: ignore[reportArgumentType]
        run_id=description.run_id,
        automation=description.automation,
        size_bytes=description.size_bytes,
        created_at=description.created_at,
    )


def artifact_page(descriptions: list[artifacts.Description], limit: int) -> ArtifactsOut:
    full = len(descriptions) == max(1, min(limit, artifacts.MAX_PAGE))
    return ArtifactsOut(
        artifacts=[artifact(d) for d in descriptions],
        next_before=descriptions[-1].id if descriptions and full else None,
    )
