"""The shapes this package answers with, over REST and as tools. A refusal names every reason, never a database error."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from . import artifacts, automations, catalogue, questions, runs, skills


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
    artifacts: list[ArtifactOut] = Field(description="in the order asked for, no body")
    next_before: int | None = Field(description="newest first: pass as `before` for the next page; null on the last one")
    next_after: int | None = Field(
        default=None, description="oldest first: pass as `after` for the next page; null on the last one"
    )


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
    skipped: list[str] = Field(
        default_factory=list, description="marks left off a figure, as `FIGn: caption`, because they lie outside its prices"
    )


InputValue = str | int | float | bool


class InputFieldIO(BaseModel):
    name: str = Field(description="a lower-case identifier; the skill reads the input by it")
    type: Literal["string", "number", "integer", "boolean"] = "string"
    description: str = ""
    required: bool = False
    default: InputValue | None = None


class ScheduleIO(BaseModel):
    times: list[str] = Field(description="times of day, HH:MM in Europe/Warsaw")
    days: list[int] = Field(default=[1, 2, 3, 4, 5, 6, 7], description="ISO weekdays, 1 Monday … 7 Sunday")


class AutomationIn(BaseModel):
    skill: str
    description: str = ""
    inputs: list[InputFieldIO] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list, description="names from the catalogue's tools, and none other")
    timeout_minutes: int = 20
    max_delay_minutes: int = Field(default=120, description="how long a run may wait for the runner before it expires")
    schedule: ScheduleIO | None = None
    enabled: bool = True
    max_turns: int = Field(default=80, description="the most turns a run may take, 1 to 400")


class RunLineOut(BaseModel):
    id: int
    automation: str
    status: Literal["queued", "running", "completed", "failed", "cancelled", "expired"]
    source: Literal["operator", "schedule", "alert"]
    reason: str | None = Field(description="why it ended as it did, when it did not simply complete")
    summary: str | None
    skill_name: str | None = Field(description="the skill it ran with, once claimed")
    skill_revision: int | None
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class AutomationOut(BaseModel):
    name: str
    skill: str
    description: str
    inputs: list[InputFieldIO]
    tools: list[str]
    timeout_minutes: int
    max_delay_minutes: int
    schedule: ScheduleIO | None
    enabled: bool
    updated_at: datetime
    last_run: RunLineOut | None
    max_turns: int
    open_questions: int = Field(description="questions its runs left that wait for the operator's answer")


class AutomationsOut(BaseModel):
    automations: list[AutomationOut]


class AutomationSavedOut(BaseModel):
    name: str
    created: bool


class CatalogToolOut(BaseModel):
    name: str
    surface: str
    description: str


class CatalogOut(BaseModel):
    skills: list[str]
    tools: list[CatalogToolOut] = Field(description="every tool a run may be given; an automation names only these")
    styles: list[str] = Field(description="the artifact styles the store can set a page in")


class RunIn(BaseModel):
    input: dict[str, InputValue] = Field(default_factory=dict)


class AlertRunIn(BaseModel):
    """A run a rule of the alerts package asked for: never from outside this process."""

    automation: str = Field(min_length=1, max_length=64)
    input: dict[str, InputValue] = Field(default_factory=dict)
    source_key: str = Field(pattern=r"^alerts:fire:[0-9]+$", description="one fire, at most one run")


class RunStartedOut(BaseModel):
    id: int
    status: str
    created: bool = Field(description="false when the same source had already made this run")


class RunArtifactOut(BaseModel):
    id: int
    title: str


class RunOut(RunLineOut):
    input: dict[str, InputValue]
    tools: list[str] | None = Field(description="the tools the run was given when it was claimed; null before that")
    result: dict | None = Field(description="what the runner reported of the process: turns, duration, error")
    artifacts: list[RunArtifactOut]


class RunsOut(BaseModel):
    runs: list[RunLineOut] = Field(description="newest first")
    next_before: int | None


class StatusOut(BaseModel):
    runner_connected: bool = Field(description="the runner asked for work within three of its periods")
    last_claim_at: datetime | None
    queued: int
    running: int
    today: int = Field(description="runs created since midnight in Warsaw")
    max_runs_per_day: int
    alerts_connected: bool
    candles_connected: bool


class ClaimedRunOut(BaseModel):
    id: int
    automation: str
    input: dict[str, InputValue]
    tools: list[str]
    timeout_minutes: int
    skill: SkillRevisionOut
    max_turns: int


class ClaimOut(BaseModel):
    run: ClaimedRunOut | None = Field(description="null when nothing waits")


def run_line(row) -> RunLineOut:
    return RunLineOut(
        id=row["id"],
        automation=row["automation_name"],
        status=row["status"],
        source=row["source"],
        reason=row["reason"],
        summary=row["summary"],
        skill_name=row["skill_name"],
        skill_revision=row["skill_revision"],
        queued_at=row["queued_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )


def _json(raw):
    import json

    return json.loads(raw) if isinstance(raw, str) else raw


def run_detail(row, saved) -> RunOut:
    return RunOut(
        **run_line(row).model_dump(),
        input=_json(row["input"]) or {},
        tools=None if row["tools"] is None else list(row["tools"]),
        result=_json(row["result"]),
        artifacts=[RunArtifactOut(id=a["id"], title=a["title"]) for a in saved],
    )


def run_page(rows, limit: int) -> RunsOut:
    full = len(rows) == max(1, min(limit, runs.MAX_PAGE))
    return RunsOut(runs=[run_line(r) for r in rows], next_before=rows[-1]["id"] if rows and full else None)


def automation_out(found: automations.Automation, last, open_questions: int = 0) -> AutomationOut:
    return AutomationOut(
        name=found.name,
        skill=found.skill,
        description=found.description,
        inputs=[InputFieldIO(**item.__dict__) for item in found.inputs],
        tools=found.tools,
        timeout_minutes=found.timeout_minutes,
        max_delay_minutes=found.max_delay_minutes,
        schedule=None if found.schedule is None else ScheduleIO(times=found.schedule.times, days=found.schedule.days),
        enabled=found.enabled,
        updated_at=found.updated_at,
        last_run=None if last is None else run_line(last),
        max_turns=found.max_turns,
        open_questions=open_questions,
    )


def automation_draft(name: str, body: AutomationIn) -> automations.AutomationDraft:
    return automations.AutomationDraft(
        name=name,
        skill=body.skill,
        description=body.description,
        inputs=[automations.InputField(**item.model_dump()) for item in body.inputs],
        tools=body.tools,
        timeout_minutes=body.timeout_minutes,
        max_delay_minutes=body.max_delay_minutes,
        schedule=None if body.schedule is None else automations.Schedule(times=body.schedule.times, days=body.schedule.days),
        enabled=body.enabled,
        max_turns=body.max_turns,
    )


def catalog(skill_names: list[str]) -> CatalogOut:
    return CatalogOut(
        skills=skill_names,
        tools=[CatalogToolOut(name=t.name, surface=t.surface, description=t.description) for t in catalogue.RUN_TOOLS],
        styles=[],
    )


def claimed(run: runs.Claimed) -> ClaimedRunOut:
    return ClaimedRunOut(
        id=run.id,
        automation=run.automation,
        input=run.input,
        tools=run.tools,
        timeout_minutes=run.timeout_minutes,
        skill=skill_revision(run.skill),
        max_turns=run.max_turns,
    )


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


def artifact_page(
    descriptions: list[artifacts.Description], limit: int, order: artifacts.Direction = "newest"
) -> ArtifactsOut:
    full = len(descriptions) == max(1, min(limit, artifacts.MAX_PAGE))
    cursor = descriptions[-1].id if descriptions and full else None
    return ArtifactsOut(
        artifacts=[artifact(d) for d in descriptions],
        next_before=cursor if order == "newest" else None,
        next_after=cursor if order == "oldest" else None,
    )


Via = Literal["terminal", "ios", "conversation", "tools"]


class QuestionOut(BaseModel):
    id: int
    automation: str
    run_id: int = Field(description="the run that left it")
    text: str
    options: list[str]
    default_answer: str = Field(description="what the next run does if the operator does not answer")
    state: Literal["open", "answered", "skipped", "expired", "withdrawn"]
    answer_option: int | None = Field(description="the chosen option, numbered from 0")
    answer_text: str | None
    answered_at: datetime | None
    answered_via: Via | None
    received_by_run: int | None = Field(description="the completed run that received the answer; it can no longer change")
    created_at: datetime
    expires_at: datetime = Field(description="when an open question stops taking an answer")


class QuestionsOut(BaseModel):
    questions: list[QuestionOut] = Field(description="newest first")
    next_before: int | None


class AnswerIn(BaseModel):
    option: int | None = Field(default=None, ge=0, description="the chosen option, numbered from 0")
    text: str | None = Field(default=None, max_length=questions.MAX_ANSWER)


class HintIn(BaseModel):
    text: str = Field(min_length=1, max_length=questions.MAX_HINT)


class HintOut(BaseModel):
    id: int
    automation: str
    text: str
    given_via: Via
    taken_by_run: int | None = Field(description="the running run that read it; it goes back if that run does not complete")
    created_at: datetime


class HintsOut(BaseModel):
    hints: list[HintOut] = Field(description="the hints no completed run has received yet")


def question(row, *, valid_days: int, now: datetime) -> QuestionOut:
    from datetime import timedelta

    return QuestionOut(
        id=row["id"],
        automation=row["automation_name"],
        run_id=row["run_id"],
        text=row["text"],
        options=list(row["options"]),
        default_answer=row["default_answer"],
        state=questions.shown_state(row["state"], row["created_at"], now, valid_days),
        answer_option=row["answer_option"],
        answer_text=row["answer_text"],
        answered_at=row["answered_at"],
        answered_via=row["answered_via"],
        received_by_run=row["taken_by_run"] if row["delivered"] else None,
        created_at=row["created_at"],
        expires_at=row["created_at"] + timedelta(days=valid_days),
    )


def question_page(rows, limit: int, *, valid_days: int, now: datetime) -> QuestionsOut:
    full = len(rows) == max(1, min(limit, questions.MAX_PAGE))
    return QuestionsOut(
        questions=[question(r, valid_days=valid_days, now=now) for r in rows],
        next_before=rows[-1]["id"] if rows and full else None,
    )


def hint(row) -> HintOut:
    return HintOut(
        id=row["id"],
        automation=row["automation_name"],
        text=row["text"],
        given_via=row["given_via"],
        taken_by_run=row["taken_by_run"],
        created_at=row["created_at"],
    )
