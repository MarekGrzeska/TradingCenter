"""The package's tools and its two servers: `/mcp` for the operator's MCP clients and the runner, each write checked by role
(`roles.py`), and the conversation's, mounted nowhere, whose writes are its list (`agent-automations-tools`)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from . import artifacts, automations, catalogue, compose, runs, skills, text
from .contract import (
    ArtifactBodyOut,
    ArtifactOut,
    ArtifactSavedOut,
    ArtifactsOut,
    AutomationIn,
    AutomationSavedOut,
    AutomationsOut,
    CatalogToolOut,
    ClaimOut,
    InputValue,
    RunOut,
    RunsOut,
    RunStartedOut,
    SkillRevisionOut,
    SkillSavedOut,
    SkillsOut,
    artifact,
    artifact_page,
    automation_draft,
    automation_out,
    claimed,
    run_detail,
    run_page,
    skill_item,
    skill_revision,
)
from .figures import CAPTION_LIMIT, Figure, Mark
from .roles import Role, require_in_tool
from .routers.deps import clock

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)
# A revision is the next row and an artifact a new one; neither destroys anything.
WRITES = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False)

SAVE_SKILL = (
    "Saves a skill as its next revision: the whole of SKILL.md and its text files by relative path. A save identical to "
    "the newest revision creates none and answers with it. Only the operator's clients at the desk may save."
)
SAVE_ARTIFACT = (
    "Saves a document as a new artifact, browsable in the terminal and the iPhone app. Give either `body`, the whole "
    "document, or — for kind=html — `body_html`, only what goes inside <body>: the store then wraps it in `style` "
    "(`house`, the house look) and replaces each @@FIGn@@ with figure FIGn of `figures`, drawn as SVG from the archive's "
    "candles with your levels and zones over them. Marks outside a figure's prices are left off and named in `skipped`. "
    "kind=html must be self-contained and inert: no script, event handler, javascript: link, frame or form, and nothing "
    "loaded from the network — embed images as data: or inline SVG; <a href> links to http(s) are fine. At most 2 MB. "
    "Every reason a save is refused comes back with its line and column. chart_drawings lists the chart drawings made "
    "with it, so the next run can remove exactly those. A run passes its run_id; the artifact is then the run's, "
    "counted against its ceiling."
)
SAVE_AUTOMATION = (
    "Creates or replaces an automation whole, by name: the skill it runs, its input fields, the tools a run is given "
    "(only names from the terminal's catalogue — no account writes, no Telegram, no teams, no rule or skill writes), the "
    "time limit, how long a run may wait for the runner, and an optional schedule of HH:MM times in Europe/Warsaw."
)
LIST_ARTIFACTS = (
    "Artifacts without bodies, newest first unless order=oldest. q is words, each found in the title or the summary "
    "whatever its case — never in the body; collection narrows to one (a skill's name, usually), automation to the artifacts its runs "
    "saved. limit=1 gives the newest, with the chart drawings its run left. Page on with before=next_before, or "
    "after=next_after when oldest first."
)
LIST_RUN_TOOLS = (
    "The closed set of tools an automation's run may be given — the only names save_automation accepts in `tools`. "
    "Nothing that writes to an account, sends a message, touches a team or writes a rule, skill or automation is here."
)
CLAIM_RUN = (
    "The runner's: the oldest waiting run, marked running by this call, with everything needed to execute it — input, "
    "the skill's newest revision whole, the tools, the time limit. Null when nothing waits."
)
FINISH_RUN = (
    "The runner's: the end of a running run — completed or failed with a reason — with a summary and what the process "
    "reported. A run that is not running is refused and stays as it was."
)


class ChartDrawingsIn(BaseModel):
    symbol: str
    ids: list[int] = Field(description="the ids draw_on_chart answered with")


DrawingColor = Literal["--color-drawing-1", "--color-drawing-2", "--color-drawing-3", "--color-drawing-4"]


class MarkIn(BaseModel):
    """A level or a zone as draw_on_chart takes it, so the same object goes to the chart and to the figure."""

    model_config = ConfigDict(populate_by_name=True)

    kind: Literal["level", "zone"]
    label: str = Field("", max_length=CAPTION_LIMIT, description="the caption beside it on the figure; keep it short")
    color: DrawingColor | None = None
    price: float | None = Field(None, description="a level's price")
    at: AwareDatetime | None = Field(None, description="where a level starts; the figure's left edge when omitted")
    top: float | None = Field(None, description="a zone's upper price")
    bottom: float | None = Field(None, description="a zone's lower price")
    from_: AwareDatetime | None = Field(None, alias="from", description="where a zone starts")
    to: AwareDatetime | None = Field(None, description="where a zone ends; the figure's right edge when omitted")

    @model_validator(mode="after")
    def _shape(self) -> MarkIn:
        if self.kind == "level" and self.price is None:
            raise ValueError("a level needs a `price`")
        if self.kind == "zone" and (self.top is None or self.bottom is None or self.top <= self.bottom):
            raise ValueError("a zone needs a `top` above its `bottom`")
        return self

    def mark(self) -> Mark:
        if self.kind == "level":
            return Mark("level", self.label, self.color, price=self.price, start=self.at)
        return Mark("zone", self.label, self.color, top=self.top, bottom=self.bottom, start=self.from_, end=self.to)


class FigureIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(pattern=r"^FIG[0-9]{1,2}$", description="FIG1, FIG2…: the body carries @@FIG1@@ where it stands")
    symbol: str = Field(description="an instrument the archive collects, e.g. US100")
    resolution: Literal["MINUTE", "MINUTE_5", "MINUTE_15", "MINUTE_30", "HOUR", "HOUR_4", "DAY", "WEEK"] = "HOUR"
    from_: AwareDatetime = Field(alias="from", description="the first candle, ISO 8601 with an offset")
    to: AwareDatetime | None = Field(None, description="the end; now when omitted")
    aria: str = Field(max_length=300, description="what the figure shows, for a screen reader")
    marks: list[MarkIn] = Field(default_factory=list, max_length=40)
    ymin: float | None = Field(None, description="the lowest price shown; the candles' lowest when omitted")
    ymax: float | None = Field(None, description="the highest price shown; the candles' highest when omitted")

    def figure(self) -> Figure:
        return Figure(
            id=self.id,
            symbol=self.symbol,
            resolution=self.resolution,
            start=self.from_,
            end=self.to,
            aria=self.aria,
            marks=tuple(mark.mark() for mark in self.marks),
            ymin=self.ymin,
            ymax=self.ymax,
        )


@dataclass(frozen=True)
class ToolContext:
    """Read when a tool is called: the lifespan fills `app.state` after the server was built."""

    app: object

    @property
    def state(self):
        return self.app.state  # pyright: ignore[reportAttributeAccessIssue]


def _refusal(detail: str, reasons: list[str]) -> ToolError:
    return ToolError(detail + ":\n- " + "\n- ".join(reasons))


Definitions = dict[str, tuple[Callable[..., Any], str, ToolAnnotations]]


class AutomationWrittenOut(BaseModel):
    name: str
    created: bool
    updated_at: AwareDatetime = Field(description="the version now stored: pass it to the next update or delete")


class ArtifactTextOut(BaseModel):
    artifact: ArtifactOut
    text: str = Field(description="the words of the document, without markup, styles or figures")
    offset: int
    next_offset: int | None = Field(description="pass as `offset` to read on; null at the end")
    total_chars: int


TEXT_PAGE = 12_000

READ_ARTIFACT_TEXT = (
    f"One artifact: its description and the words of its body — no markup, styles or figures — {TEXT_PAGE} characters "
    "at a time from `offset`. Read on with next_offset only when what you need is further in."
)
CREATE_AUTOMATION = (
    SAVE_AUTOMATION.replace("Creates or replaces an automation whole, by name", "Creates a new automation")
    + " Refused when the name exists: read it with list_automations and update it instead."
)
UPDATE_AUTOMATION = (
    "Replaces an existing automation whole — every field, so send the ones you keep too. `updated_at` is the version "
    "you read (list_automations, or the last create or update); refused when it changed since, so you never overwrite "
    "what you have not seen. The same rules as create_automation."
)
DELETE_AUTOMATION = (
    "Deletes an automation; its runs and their artifacts stay, and runs still waiting are cancelled. `updated_at` is the "
    "version you read; refused when it changed since. Only when the operator asks for it."
)


class RunToolsOut(BaseModel):
    tools: list[CatalogToolOut]


def _define(ctx: ToolContext, check: Callable[[Role], None]) -> Definitions:
    """Every tool once, by name: its body, its description, its annotations. `check` is the one thing the two servers
    do differently: the caller's role under `/mcp`, nothing for the conversation."""
    defined: Definitions = {}

    def tool(name: str, description: str, annotations: ToolAnnotations):
        def keep(fn: Callable[..., Any]) -> Callable[..., Any]:
            defined[name] = (fn, description, annotations)
            return fn

        return keep

    @tool("list_skills", "Every skill with its newest revision, author and size.", READ_ONLY)
    async def list_skills() -> SkillsOut:
        async with ctx.state.pool.acquire() as conn:
            return SkillsOut(skills=[skill_item(row) for row in await skills.listing(conn)])

    @tool("read_skill", "One revision of a skill, whole — the newest unless `revision` is given.", READ_ONLY)
    async def read_skill(name: str, revision: int | None = None) -> SkillRevisionOut:
        async with ctx.state.pool.acquire() as conn:
            try:
                return skill_revision(await skills.read(conn, name, revision))
            except skills.SkillNotFound as err:
                raise ToolError(f"no such skill: {err}") from None

    @tool("save_skill", SAVE_SKILL, WRITES)
    async def save_skill(
        name: str, description: str, skill_md: str, files: dict[str, str] | None = None
    ) -> SkillSavedOut:
        check(Role.WRITER)
        draft = skills.SkillDraft(name=name, description=description, skill_md=skill_md, files=files or {})
        async with ctx.state.pool.acquire() as conn:
            try:
                saved = await skills.save(conn, draft, "agent")
            except skills.SkillRefused as err:
                raise _refusal(f"the skill {name} was not saved", err.reasons) from None
        return SkillSavedOut(name=name, revision=saved.revision, created=saved.created)

    @tool("list_artifacts", LIST_ARTIFACTS, READ_ONLY)
    async def list_artifacts(
        q: str | None = None,
        collection: str | None = None,
        automation: str | None = None,
        order: Literal["newest", "oldest"] = "newest",
        limit: int = 20,
        before: int | None = None,
        after: int | None = None,
    ) -> ArtifactsOut:
        if (order == "newest" and after is not None) or (order == "oldest" and before is not None):
            raise ToolError("`before` pages newest first and `after` oldest first")
        if q is not None and len(q) > artifacts.MAX_QUERY:
            raise ToolError(f"q may be at most {artifacts.MAX_QUERY} characters")
        async with ctx.state.pool.acquire() as conn:
            found = await artifacts.listing(
                conn,
                q=q,
                collection=collection,
                automation=automation,
                direction=order,
                cursor=before if order == "newest" else after,
                limit=limit,
            )
        return artifact_page(found, limit, order)

    @tool("read_artifact", "One artifact: its description and its whole body.", READ_ONLY)
    async def read_artifact(artifact_id: int) -> ArtifactBodyOut:
        async with ctx.state.pool.acquire() as conn:
            try:
                description, body = await artifacts.read(conn, artifact_id)
            except artifacts.ArtifactNotFound:
                raise ToolError(f"the artifact {artifact_id} does not exist") from None
        return ArtifactBodyOut(artifact=artifact(description), body=body)

    @tool("save_artifact", SAVE_ARTIFACT, WRITES)
    async def save_artifact(
        title: str,
        kind: Literal["html", "markdown"],
        collection: str,
        body: str | None = None,
        body_html: str | None = None,
        style: str = "house",
        figures: list[FigureIn] | None = None,
        summary: str = "",
        source_url: str | None = None,
        symbol: str | None = None,
        chart_drawings: ChartDrawingsIn | None = None,
        run_id: int | None = None,
    ) -> ArtifactSavedOut:
        check(Role.WRITER if run_id is None else Role.RUNNER)
        if (body is None) == (body_html is None):
            raise ToolError("give either `body`, the whole document, or `body_html`, the inside of <body> — one of them")
        if body_html is not None and kind != "html":
            raise ToolError("`body_html` makes an html artifact; a markdown one sends `body`")
        if figures and body_html is None:
            raise ToolError("`figures` are drawn into `body_html`; a whole `body` carries its own")
        skipped: list[str] = []
        if body_html is not None:
            try:
                composed = await compose.compose(
                    title,
                    body_html,
                    style,
                    [figure.figure() for figure in figures or []],
                    getattr(ctx.state, "candles", None),
                    now=clock(ctx.state),
                )
            except artifacts.ArtifactRefused as err:
                raise _refusal("the artifact was not saved", err.reasons) from None
            body, skipped = composed.document, composed.skipped
        assert body is not None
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
            run_id=run_id,
        )
        async with ctx.state.pool.acquire() as conn:
            try:
                saved = await artifacts.save(
                    conn,
                    draft,
                    "agent" if run_id is None else "run",
                    max_per_run=ctx.state.settings.max_artifacts_per_run,
                )
            except artifacts.ArtifactRefused as err:
                raise _refusal("the artifact was not saved", err.reasons) from None
        return ArtifactSavedOut(id=saved, title=title.strip(), size_bytes=len(body.encode("utf-8")), skipped=skipped)

    @tool("list_automations", "Every automation with its newest run.", READ_ONLY)
    async def list_automations() -> AutomationsOut:
        async with ctx.state.pool.acquire() as conn:
            return AutomationsOut(automations=[automation_out(a, last) for a, last in await automations.listing(conn)])

    @tool("read_artifact_text", READ_ARTIFACT_TEXT, READ_ONLY)
    async def read_artifact_text(artifact_id: int, offset: int = 0) -> ArtifactTextOut:
        if offset < 0:
            raise ToolError("offset starts at 0")
        async with ctx.state.pool.acquire() as conn:
            try:
                description, body = await artifacts.read(conn, artifact_id)
            except artifacts.ArtifactNotFound:
                raise ToolError(f"the artifact {artifact_id} does not exist") from None
        words = text.words_of(body, description.kind)
        end = offset + TEXT_PAGE
        return ArtifactTextOut(
            artifact=artifact(description),
            text=words[offset:end],
            offset=offset,
            next_offset=end if end < len(words) else None,
            total_chars=len(words),
        )

    async def _write(name: str, automation: AutomationIn, expect: automations.Expect) -> AutomationWrittenOut:
        check(Role.WRITER)
        async with ctx.state.pool.acquire() as conn:
            try:
                saved, created = await automations.save(conn, automation_draft(name, automation), expect=expect)
            except automations.AutomationRefused as err:
                raise _refusal(f"the automation {name} was not saved", err.reasons) from None
        return AutomationWrittenOut(name=name, created=created, updated_at=saved.updated_at)

    @tool("create_automation", CREATE_AUTOMATION, WRITES)
    async def create_automation(name: str, automation: AutomationIn) -> AutomationWrittenOut:
        return await _write(name, automation, "new")

    @tool("update_automation", UPDATE_AUTOMATION, WRITES)
    async def update_automation(name: str, automation: AutomationIn, updated_at: AwareDatetime) -> AutomationWrittenOut:
        return await _write(name, automation, updated_at)

    @tool("delete_automation", DELETE_AUTOMATION, ToolAnnotations(readOnlyHint=False, destructiveHint=True))
    async def delete_automation(name: str, updated_at: AwareDatetime) -> AutomationSavedOut:
        check(Role.WRITER)
        async with ctx.state.pool.acquire() as conn:
            try:
                await automations.delete(conn, name, expect=updated_at)
            except automations.AutomationNotFound:
                raise ToolError(f"there is no automation {name}") from None
            except automations.AutomationRefused as err:
                raise _refusal(f"the automation {name} was not deleted", err.reasons) from None
        return AutomationSavedOut(name=name, created=False)

    @tool("save_automation", SAVE_AUTOMATION, WRITES)
    async def save_automation(name: str, automation: AutomationIn) -> AutomationSavedOut:
        check(Role.WRITER)
        async with ctx.state.pool.acquire() as conn:
            try:
                _, created = await automations.save(conn, automation_draft(name, automation))
            except automations.AutomationRefused as err:
                raise _refusal(f"the automation {name} was not saved", err.reasons) from None
        return AutomationSavedOut(name=name, created=created)

    @tool(
        "run_automation",
        "Queues a run of an automation with this input, as the operator; the runner on the server picks it up within a "
        "minute. Counted against the daily ceiling.",
        WRITES,
    )
    async def run_automation(name: str, input: dict[str, InputValue] | None = None) -> RunStartedOut:
        check(Role.WRITER)
        async with ctx.state.pool.acquire() as conn:
            try:
                started = await runs.start(
                    conn,
                    name,
                    dict(input or {}),
                    source="operator",
                    source_key=runs.operator_key(),
                    max_per_day=ctx.state.settings.max_runs_per_day,
                    now=clock(ctx.state),
                )
            except runs.RunRefused as err:
                raise _refusal(f"the automation {name} was not run", err.reasons) from None
        return RunStartedOut(id=started.id, status=started.status, created=started.created)

    @tool("list_runs", "Runs of automations, newest first; one automation's when it is named.", READ_ONLY)
    async def list_runs(automation: str | None = None, limit: int = 20, before: int | None = None) -> RunsOut:
        async with ctx.state.pool.acquire() as conn:
            rows = await runs.listing(conn, automation=automation, before=before, limit=limit)
        return run_page(rows, limit)

    @tool("read_run", "One run of an automation: input, how it ended and why, and the artifacts it saved.", READ_ONLY)
    async def read_run(run_id: int) -> RunOut:
        async with ctx.state.pool.acquire() as conn:
            try:
                row, saved = await runs.read(conn, run_id)
            except runs.RunNotFound:
                raise ToolError(f"the run {run_id} does not exist") from None
        return run_detail(row, saved)

    @tool("list_run_tools", LIST_RUN_TOOLS, READ_ONLY)
    async def list_run_tools() -> RunToolsOut:
        return RunToolsOut(
            tools=[CatalogToolOut(name=t.name, surface=t.surface, description=t.description) for t in catalogue.RUN_TOOLS]
        )

    @tool("claim_run", CLAIM_RUN, WRITES)
    async def claim_run() -> ClaimOut:
        check(Role.RUNNER)
        async with ctx.state.pool.acquire() as conn:
            run = await runs.claim(conn, clock(ctx.state))
        return ClaimOut(run=None if run is None else claimed(run))

    @tool("finish_run", FINISH_RUN, WRITES)
    async def finish_run(
        run_id: int,
        status: Literal["completed", "failed"],
        reason: str | None = None,
        summary: str | None = None,
        result: dict[str, Any] | None = None,
    ) -> RunOut:
        check(Role.RUNNER)
        async with ctx.state.pool.acquire() as conn:
            try:
                await runs.finish(
                    conn, run_id, status, reason=reason, summary=summary, result=result, now=clock(ctx.state)
                )
                row, saved = await runs.read(conn, run_id)
            except runs.RunNotFound:
                raise ToolError(f"the run {run_id} does not exist") from None
            except runs.RunRefused as err:
                raise _refusal(f"the run {run_id} was not finished", err.reasons) from None
        return run_detail(row, saved)

    return defined


OPERATOR_TOOLS = (
    "list_skills", "read_skill", "save_skill", "list_artifacts", "read_artifact", "save_artifact", "list_automations",
    "list_run_tools", "save_automation", "run_automation", "list_runs", "read_run", "claim_run", "finish_run",
)
# The conversation's, by the name it is offered under: the teams' tools already announce `list_runs` and `read_run`, and
# a name two sources announce goes to whichever was listed first. Never a skill or an artifact write, nor the runner's.
CONVERSATION_TOOLS: dict[str, str] = {
    "list_skills": "list_skills",
    "read_skill": "read_skill",
    "list_artifacts": "list_artifacts",
    "read_artifact": "read_artifact_text",
    "list_automations": "list_automations",
    "list_run_tools": "list_run_tools",
    "create_automation": "create_automation",
    "update_automation": "update_automation",
    "delete_automation": "delete_automation",
    "run_automation": "run_automation",
    "list_automation_runs": "list_runs",
    "read_automation_run": "read_run",
}


def _add(mcp: FastMCP, defined: Definitions, name: str, offered_as: str) -> None:
    fn, description, annotations = defined[name]
    mcp.add_tool(fn, name=offered_as, description=description, annotations=annotations)


def register(mcp: FastMCP, ctx: ToolContext) -> None:
    """The surface under `/mcp`: every tool, each write checked against the caller's role."""
    defined = _define(ctx, lambda role: require_in_tool(ctx.state.settings, role))
    for name in OPERATOR_TOOLS:
        _add(mcp, defined, name, name)


def _the_conversation(role: Role) -> None:
    """Its one caller is the operator's conversation in this process; what it may do is the list it was given."""


def register_for_conversation(mcp: FastMCP, ctx: ToolContext) -> None:
    """The conversation's surface: reading, and creating, updating, deleting and running an automation."""
    defined = _define(ctx, _the_conversation)
    for offered_as, name in CONVERSATION_TOOLS.items():
        _add(mcp, defined, name, offered_as)
