"""The shapes this module answers with — snake_case on the wire, same convention as market-data's. Not
generated: this module's contract is hand-written on both sides."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator, model_validator

from .claude_code import CLAUDE_CODE_DISPLAY_NAME, CLAUDE_CODE_MODEL_ID, Engine, engine_of
from .models import (
    MAX_NOTE_CHARS,
    ChartCommand,
    ChartDrawing,
    ChartFocus,
    ChartIndicator,
    ChartLevel,
    ChartSnapshot,
    ChartSpan,
    ChartZone,
    Message,
    PromptRevision,
    RecordedCall,
    Session,
    StrategyInView,
    ToolCall,
    UsageAggregate,
)
from .models_catalogue import ModelCatalogueEntry
from .tools.chart import CHART_TOOL_NAME, DRAWING_COLORS
from .tools.drawings import DRAW_TOOL_NAME, LIST_DRAWINGS_TOOL_NAME

# A name the operator types, so it may be longer than a derived title — but not unbounded: the
# conversation list is a narrow column, and a title past this is one nothing can show.
TITLE_MAX_CHARS = 120

# Tools this module runs itself. Imported rather than spelled again: a tool's name is
# decided where the tool is written.
MODULE_TOOL_NAMES = frozenset({CHART_TOOL_NAME, DRAW_TOOL_NAME, LIST_DRAWINGS_TOOL_NAME})


class ModelOut(BaseModel):
    id: str
    display_name: str
    cost_rank: int
    # Per 1,000,000 tokens, the unit providers quote, published in the unit it is configured in. Strings,
    # not numbers: a rate round-trips exactly as text, and the terminal reads these to render, never to compute.
    input_rate_per_1m: str
    output_rate_per_1m: str
    # Who answers: a model of the API this process calls and pays for, or Claude Code on the server, reached through
    # its channel on the operator's subscription (`agent-claude-code`).
    engine: Engine = "api"
    # Whether it can answer right now. Always true for a model of the API; for Claude Code, whether its channel asked
    # for messages lately.
    available: bool = True

    @classmethod
    def from_entry(cls, entry: ModelCatalogueEntry) -> ModelOut:
        return cls(
            id=entry.id,
            display_name=entry.display_name,
            cost_rank=entry.cost_rank,
            input_rate_per_1m=str(entry.input_rate_per_1m),
            output_rate_per_1m=str(entry.output_rate_per_1m),
        )

    @classmethod
    def claude_code(cls, *, cost_rank: int, available: bool) -> ModelOut:
        return cls(
            id=CLAUDE_CODE_MODEL_ID,
            display_name=CLAUDE_CODE_DISPLAY_NAME,
            cost_rank=cost_rank,
            input_rate_per_1m="0",
            output_rate_per_1m="0",
            engine="claude_code",
            available=available,
        )


class SessionOut(BaseModel):
    id: int
    title: str | None
    current_model_id: str
    # Fixed when the conversation starts: a model change within the same engine is allowed, across engines refused.
    engine: Engine
    created_at: datetime
    last_active_at: datetime

    @classmethod
    def from_session(cls, session: Session) -> SessionOut:
        return cls(
            id=session.id,
            title=session.title,
            current_model_id=session.current_model_id,
            engine=engine_of(session.current_model_id),
            created_at=session.created_at,
            last_active_at=session.last_active_at,
        )


def _source_of(tool_name: str) -> str:
    return "module" if tool_name in MODULE_TOOL_NAMES else "server"


class ToolCallOut(BaseModel):
    """One tool call, published in exactly one shape whether it leaves as a stream event or hangs off a reloaded
    transcript. No `id` and no `created_at`: the live event has neither, and a field one path cannot fill is unreliable."""

    # Which round of the turn, and where within it. These say whether three calls were one round of three
    # or three rounds of one, which is the difference between a model surveying and a model iterating.
    round_index: int
    position: int
    tool_name: str
    arguments: dict
    # ok, refused, unavailable or unknown, and the four never collapse into fewer. `unknown` is the one
    # only a call that can move the account ever gets, and it means an order may be sitting there.
    outcome: str = Field(examples=["ok", "refused", "unavailable", "unknown"])
    # The text the model itself received, not a summary of it: a caller shown a summary cannot tell that
    # the model was handed something else.
    result_text: str
    duration_ms: int
    # Who ran it: the tool server, or this module itself. Derived from the name rather than stored, so
    # there is one list of the module's own tools and no column that can disagree with it.
    source: str = Field(examples=["server", "module"])

    @classmethod
    def from_tool_call(cls, call: ToolCall) -> ToolCallOut:
        return cls(
            round_index=call.round_index,
            position=call.position,
            tool_name=call.tool_name,
            arguments=call.arguments,
            outcome=call.outcome,
            result_text=call.result_text,
            duration_ms=call.duration_ms,
            source=_source_of(call.tool_name),
        )

    @classmethod
    def from_recorded(cls, call: RecordedCall, position: int) -> ToolCallOut:
        return cls(
            round_index=call.round_index,
            position=position,
            tool_name=call.name,
            arguments=call.arguments,
            outcome=call.outcome,
            result_text=call.text,
            duration_ms=call.duration_ms,
            source=_source_of(call.name),
        )


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    model_id: str | None
    prompt_version: str | None
    incomplete: bool
    # Published beside `incomplete` rather than folded into it: the panel says two different things about
    # the two, and a caller that knows only `incomplete` still reads a stopped reply correctly.
    stopped: bool
    created_at: datetime
    # Empty for an operator's message and for an agent message that asked nothing — never absent, never
    # null. "No calls" and "the calls were lost on the way" are two different facts.
    tool_calls: list[ToolCallOut] = Field(default_factory=list)

    @classmethod
    def from_message(cls, message: Message, tool_calls: Sequence[ToolCall] = ()) -> MessageOut:
        return cls(
            id=message.id,
            role=message.role.value,
            content=message.content,
            model_id=message.model_id,
            prompt_version=message.prompt_version,
            incomplete=message.incomplete,
            stopped=message.stopped,
            created_at=message.created_at,
            tool_calls=[ToolCallOut.from_tool_call(call) for call in tool_calls],
        )


class CreateSessionIn(BaseModel):
    # Absent or null both mean "no preference" — the route resolves it to the module's default, the same
    # as a session created with no model named at all.
    model_id: str | None = None


class PatchSessionIn(BaseModel):
    """Both fields optional, at least one required — one route for two edits an operator makes at
    different moments and never together."""

    model_id: str | None = None
    title: str | None = None

    @field_validator("title")
    @classmethod
    def _title_is_a_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        collapsed = " ".join(value.split())
        if not collapsed:
            raise ValueError(
                "title is blank — a session with no name would drop off the list "
                "entirely, which is not what renaming asks for. Delete it instead."
            )
        if len(collapsed) > TITLE_MAX_CHARS:
            raise ValueError(f"title is longer than {TITLE_MAX_CHARS} characters")
        return collapsed

    @model_validator(mode="after")
    def _asks_for_something(self) -> PatchSessionIn:
        if self.model_id is None and self.title is None:
            raise ValueError("neither model_id nor title given — this request changes nothing")
        return self


class ChartIndicatorIn(BaseModel):
    id: str
    params: dict[str, float] = Field(default_factory=dict)
    color: str | None = None


class ChartSnapshotIn(BaseModel):
    """What the caller is drawing right now. Optional everywhere: a consumer without a chart has nothing
    to send, and a turn without this behaves exactly as it did before the field existed."""

    symbol: str | None = None
    resolution: str | None = None
    indicators: list[ChartIndicatorIn] = Field(default_factory=list)
    visible_from: datetime | None = None
    visible_to: datetime | None = None

    def to_snapshot(self) -> ChartSnapshot:
        return ChartSnapshot(
            symbol=self.symbol,
            resolution=self.resolution,
            indicators=[
                ChartIndicator(id=i.id, params=i.params, color=i.color) for i in self.indicators
            ],
            visible_from=self.visible_from,
            visible_to=self.visible_to,
        )


# A strategy document is a few kilobytes; past this the text is not a document someone is editing, and cutting it would
# hand the model a document that does not exist.
STRATEGY_DRAFT_MAX_CHARS = 32_000


class StrategyInViewIn(BaseModel):
    strategy_id: int | None = Field(default=None, ge=1, description="null for a new strategy not saved yet")
    revision: int | None = Field(default=None, ge=1, description="the revision the editor is based on")
    draft: str | None = Field(
        default=None,
        max_length=STRATEGY_DRAFT_MAX_CHARS,
        description="the editor's text, only when it differs from that revision",
    )

    def to_view(self) -> StrategyInView:
        return StrategyInView(strategy_id=self.strategy_id, revision=self.revision, draft=self.draft)


class SendMessageIn(BaseModel):
    content: str
    chart: ChartSnapshotIn | None = Field(
        default=None,
        description="what the caller is drawing as it asks; given to the model as context "
        "for this turn only, never written to the transcript",
    )
    strategy: StrategyInViewIn | None = Field(
        default=None,
        description="the strategy the caller has open as it asks; context for this turn only, never written to "
        "the transcript",
    )


class ChartIndicatorOut(BaseModel):
    id: str
    params: dict[str, float]
    color: str | None


class ChartFocusOut(BaseModel):
    from_: datetime | None = Field(default=None, serialization_alias="from")
    to: datetime | None = None
    around: datetime | None = None
    bars: int | None = None
    last_bars: int | None = None

    @classmethod
    def from_focus(cls, focus: ChartFocus) -> ChartFocusOut:
        return cls(
            from_=focus.from_,
            to=focus.to,
            around=focus.around,
            bars=focus.bars,
            last_bars=focus.last_bars,
        )


class ChartCommandOut(BaseModel):
    """What the chart should show now, and the sequence number that says so. Several commands the consumer
    missed arrive folded into one, and a field left null by every one of them is still null here."""

    sequence: int
    symbol: str | None
    resolution: str | None
    indicators: list[ChartIndicatorOut] | None
    focus: ChartFocusOut | None
    created_at: datetime

    @classmethod
    def from_command(cls, command: ChartCommand) -> ChartCommandOut:
        return cls(
            sequence=command.sequence,
            symbol=command.symbol,
            resolution=command.resolution,
            indicators=None
            if command.indicators is None
            else [
                ChartIndicatorOut(id=i.id, params=i.params, color=i.color)
                for i in command.indicators
            ],
            focus=None if command.focus is None else ChartFocusOut.from_focus(command.focus),
            created_at=command.created_at,
        )


class ChartLevelOut(BaseModel):
    kind: Literal["level"] = "level"
    price: float
    at: datetime | None


class ChartZoneOut(BaseModel):
    kind: Literal["zone"] = "zone"
    top: float
    bottom: float
    from_: datetime | None = Field(default=None, serialization_alias="from")
    to: datetime | None


class ChartPointOut(BaseModel):
    time: datetime
    price: float


class ChartTrendlineOut(BaseModel):
    kind: Literal["trendline"] = "trendline"
    a: ChartPointOut
    b: ChartPointOut


class ChartSpanOut(BaseModel):
    """A stretch of time with no price. `start`/`end` rather than the zone's `from`/`to`: `from` needs an alias in
    Python, and a span's pair is the whole shape rather than an optional bound on one."""

    kind: Literal["span"] = "span"
    start: datetime
    end: datetime | None


ChartGeometryOut = Annotated[
    ChartLevelOut | ChartZoneOut | ChartTrendlineOut | ChartSpanOut, Field(discriminator="kind")
]


class ChartDrawingOut(BaseModel):
    """One object standing on an instrument's chart. The geometry is a union discriminated by `kind`, with
    each shape's fields named for what they are. No cursor: this is state, read whole and replaced whole."""

    id: int
    symbol: str
    geometry: ChartGeometryOut
    label: str | None
    color: str | None
    # Markdown, read whole on a click; null when the drawing carries none.
    note: str | None
    # Whether the chart draws it. A hidden drawing is published like any other: the list in the terminal
    # is the only way back to it, and a read that left it out would hide it for good.
    hidden: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_drawing(cls, drawing: ChartDrawing) -> ChartDrawingOut:
        geometry = drawing.geometry
        shape: ChartGeometryOut
        if isinstance(geometry, ChartLevel):
            shape = ChartLevelOut(price=geometry.price, at=geometry.at)
        elif isinstance(geometry, ChartZone):
            shape = ChartZoneOut(
                top=geometry.top, bottom=geometry.bottom, from_=geometry.from_, to=geometry.to
            )
        elif isinstance(geometry, ChartSpan):
            shape = ChartSpanOut(start=geometry.start, end=geometry.end)
        else:
            shape = ChartTrendlineOut(
                a=ChartPointOut(time=geometry.a.time, price=geometry.a.price),
                b=ChartPointOut(time=geometry.b.time, price=geometry.b.price),
            )
        return cls(
            id=drawing.id,
            symbol=drawing.symbol,
            geometry=shape,
            label=geometry.label,
            color=geometry.color,
            note=geometry.note,
            hidden=drawing.hidden,
            created_at=drawing.created_at,
            updated_at=drawing.updated_at,
        )


class PatchDrawingIn(BaseModel):
    """What the operator may correct by hand: the prices, a span's moments, the caption and the note. Not `kind` and
    not `symbol` — a level that became a zone is a different drawing. One field per *role*, not per column."""

    price: float | None = Field(default=None, description="a level's price")
    top: float | None = Field(default=None, description="a zone's upper price")
    bottom: float | None = Field(default=None, description="a zone's lower price")
    a_price: float | None = Field(default=None, description="a trend line's first price")
    b_price: float | None = Field(default=None, description="a trend line's second price")
    start: datetime | None = Field(default=None, description="a span's start")
    end: datetime | None = Field(default=None, description="a span's end; a span without one cannot be given one here")
    label: str | None = None
    note: str | None = Field(
        default=None,
        max_length=MAX_NOTE_CHARS,
        description=f"Markdown up to {MAX_NOTE_CHARS} characters; an empty string takes the note away",
    )
    # Hiding is a correction of the drawing like any other, so it rides this route. `None` keeps meaning
    # "leave it", which lets a price correction travel without saying anything about visibility.
    hidden: bool | None = None
    color: str | None = Field(default=None, description="a drawing palette token; the same ones the agent draws in")

    @field_validator("color")
    @classmethod
    def _is_a_drawing_colour(cls, value: str | None) -> str | None:
        if value is not None and value not in DRAWING_COLORS:
            raise ValueError(f"color must be one of {', '.join(DRAWING_COLORS)}")
        return value

    @field_validator("price", "top", "bottom", "a_price", "b_price")
    @classmethod
    def _is_a_price(cls, value: float | None, info: ValidationInfo) -> float | None:
        if value is None:
            return None
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{info.field_name} must be a price above zero")
        return value

    @field_validator("start", "end")
    @classmethod
    def _carries_an_offset(cls, value: datetime | None, info: ValidationInfo) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError(f"{info.field_name} must carry a UTC offset, e.g. 2026-12-09T14:30:00Z")
        return value

    @field_validator("label")
    @classmethod
    def _label_is_a_caption(cls, value: str | None) -> str | None:
        # Blank refused rather than taken as "clear it": a request that means to erase should say so in
        # a way a dropped field cannot be mistaken for.
        if value is None:
            return None
        collapsed = " ".join(value.split())
        if not collapsed:
            raise ValueError("label is blank — send the text it should read instead")
        return collapsed

    @model_validator(mode="after")
    def _asks_for_something(self) -> PatchDrawingIn:
        if all(
            field is None
            for field in (
                self.price,
                self.top,
                self.bottom,
                self.a_price,
                self.b_price,
                self.label,
                self.hidden,
                self.start,
                self.end,
                self.note,
            )
        ):
            raise ValueError("this request changes nothing")
        return self


class UsageAggregateOut(BaseModel):
    key: str
    input_tokens: int
    output_tokens: int
    # A string, like every other cost/rate on this contract — see ModelOut.
    cost: str
    unknown_count: int

    @classmethod
    def from_aggregate(cls, aggregate: UsageAggregate) -> UsageAggregateOut:
        return cls(
            key=aggregate.key,
            input_tokens=aggregate.input_tokens,
            output_tokens=aggregate.output_tokens,
            cost=str(aggregate.cost),
            unknown_count=aggregate.unknown_count,
        )


class UsageSummaryOut(BaseModel):
    total_cost: str
    by_model: list[UsageAggregateOut]
    by_session: list[UsageAggregateOut]
    by_day: list[UsageAggregateOut]


class TranscriptionOut(BaseModel):
    """What the operator said, for the client to send as an ordinary message: the recording itself is gone."""

    text: str
    language: str | None


class PromptOut(BaseModel):
    version: str
    with_tools: str
    without_tools: str
    updated_at: datetime

    @classmethod
    def from_revision(cls, revision: PromptRevision) -> PromptOut:
        return cls(
            version=revision.version,
            with_tools=revision.with_tools_body,
            without_tools=revision.without_tools_body,
            updated_at=revision.created_at,
        )


class PromptUpdateIn(BaseModel):
    with_tools: str
    without_tools: str

    @field_validator("with_tools", "without_tools")
    @classmethod
    def _not_blank(cls, value: str, info: ValidationInfo) -> str:
        if not value.strip():
            raise ValueError(
                f"{info.field_name} is blank — an agent needs a system prompt to run with."
            )
        return value
