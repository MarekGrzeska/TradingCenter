"""The shapes this package answers with. Refusals name themselves and carry every problem, never a database error."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .costs import CostModel
from .labels import MAX_GROUP, MAX_STRATEGIES, MAX_TAGS, OriginKind, Status

RunStatus = Literal["queued", "running", "done", "failed", "cancelled"]
Requester = Literal["operator", "agent", "automation"]
Author = Literal["operator", "agent", "automation"]
_AUTOMATION_RUN = "the run of an automation that asked for it, when `requested_by` is `automation`"
CostsSource = Literal["request", "broker", "operator", "none"]
_COSTS_SOURCE = (
    "where the run's costs came from: the request, the instrument's profile read off the broker or typed by the "
    "operator, or `none` — a run without costs"
)
_WITHOUT_COSTS = "the result leaves out spread, slippage and financing — a choice, not a model of zeros"


class ProblemOut(BaseModel):
    path: str = Field(description="where in the document or request, e.g. `entries[0].when`")
    message: str
    column: int | None = Field(description="1-based character in the formula, when the problem is in one")
    hint: str | None = Field(description="the nearest known name, or what to write instead")


class ProblemsOut(BaseModel):
    detail: str
    problems: list[ProblemOut]


class RunAcceptedOut(BaseModel):
    id: int
    strategy_id: int
    revision: int = Field(description="the revision the run is of — the latest at the moment it was asked, if none was named")
    status: RunStatus


class RunsDeletedOut(BaseModel):
    deleted: list[int] = Field(description="the runs that are gone, in the order asked — their trials still count")


class RunCancelledOut(BaseModel):
    id: int
    status: RunStatus = Field(description="the status after the request")
    was: RunStatus = Field(description="the status the run had when the cancellation arrived")


class HeadlineOut(BaseModel):
    """The few numbers a list of runs shows; the rest is `GET /runs/{id}`. Null where the report has none."""

    trades: int | None
    total_r: float | None = Field(description="null without a stop, which has no 1 R")
    expectancy_r: float | None
    max_drawdown_r: float | None
    sharpe: float | None
    return_pct: float | None = Field(default=None, description="null for a run recorded before engine version 3")
    annual_return_pct: float | None = Field(default=None, description="the report's, so runs of different lengths compare")
    costs_source: CostsSource = Field(description=_COSTS_SOURCE)
    without_costs: bool = Field(description=_WITHOUT_COSTS)


class RunSummaryOut(BaseModel):
    id: int
    strategy_id: int
    revision: int
    status: RunStatus
    reason: str | None
    engine_version: int | None
    request: dict
    requested_by: Requester
    automation_run_id: int | None = Field(default=None, description=_AUTOMATION_RUN)
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    headline: HeadlineOut | None = Field(description="null until the run is done")


class YearOut(BaseModel):
    trades: int
    total_r: float | None = Field(description="null without a stop")
    total_pct: float | None = Field(default=None, description="the trades' results in % of equity at entry, summed")


class CostsByComponentOut(BaseModel):
    spread: float
    slippage: float
    financing: float


class BuyAndHoldOut(BaseModel):
    return_pct: float | None
    entry_price: float | None
    exit_price: float | None


class RandomEntryOut(BaseModel):
    repetitions: int
    seed: int
    entry: Literal["market"]
    average_trades: float | None
    median_total_r: float | None
    p5_total_r: float | None
    p95_total_r: float | None
    median_return_pct: float | None = None
    p5_return_pct: float | None = None
    p95_return_pct: float | None = None


class SkippedOut(BaseModel):
    skipped: str


class BenchmarksOut(BaseModel):
    buy_and_hold: BuyAndHoldOut | None
    random_entry: RandomEntryOut | SkippedOut | None


class ReportOut(BaseModel):
    """Numbers and nothing else — no field judges the strategy (`strategies-reports`). An unmeasurable number is null,
    never zero."""

    trades: int
    no_trades: bool
    rejected_entries: int
    decision_bars: int
    pessimistic_resolutions: int
    win_rate: float | None
    expectancy_r: float | None = Field(description="null without a stop, as every metric in R")
    expectancy_pct: float | None = Field(default=None, description="mean result in % of the equity at entry")
    total_r: float | None
    profit_factor: float | None
    max_drawdown_r: float | None
    longest_losing_streak: int | None
    average_bars_held: float | None
    exposure: float | None
    total_r_without_best_5: float | None
    total_pct_without_best_5: float | None = None
    worst_mae_pct: float | None = Field(default=None, description="the deepest open loss of any trade, in % of its equity at entry")
    final_equity: float | None
    return_pct: float | None
    annual_return_pct: float | None
    max_drawdown_pct: float | None
    sharpe: float | None
    sortino: float | None
    calmar: float | None
    by_year: dict[str, YearOut] = Field(description="calendar years (UTC) of the trades' exits")
    costs: CostsByComponentOut
    benchmarks: BenchmarksOut
    annualisation: str
    costs_source: CostsSource = Field(description=_COSTS_SOURCE)
    costs_fetched_at: datetime | None = Field(description="when the broker's profile was read; null for any other source")
    margin_factor: float | None = Field(
        default=None, description="the instrument's deposit as a fraction of a position's value, when the size was computed from it"
    )
    without_costs: bool = Field(description=_WITHOUT_COSTS)
    equity: list[tuple[int, float | None]] | None = Field(
        default=None,
        description="nominal equity at each UTC midnight of the range, epoch seconds — the series the ratios come from; "
        "null for a report of engine version 1, which did not record it",
    )


class ComparedRunOut(BaseModel):
    """One run of a comparison: what it was made of and the numbers a reader weighs. Nothing ranks it."""

    run_id: int
    strategy_id: int
    revision: int
    params: dict[str, float]
    trades: int | None
    win_rate: float | None
    expectancy_r: float | None
    expectancy_pct: float | None
    total_r: float | None
    return_pct: float | None
    profit_factor: float | None
    max_drawdown_r: float | None
    max_drawdown_pct: float | None
    worst_mae_pct: float | None
    sharpe: float | None
    sortino: float | None
    calmar: float | None
    longest_losing_streak: int | None
    total_r_without_best_5: float | None
    pessimistic_resolutions: int | None


class ComparisonOut(BaseModel):
    runs: list[ComparedRunOut] = Field(description="in the order asked; same range, costs and engine version")


class RunOut(BaseModel):
    id: int
    strategy_id: int
    revision: int
    status: RunStatus
    reason: str | None
    engine_version: int | None
    request: dict
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    requested_by: Requester
    automation_run_id: int | None = Field(default=None, description=_AUTOMATION_RUN)
    report: ReportOut | None
    provenance: dict | None


class LatestRunOut(BaseModel):
    """The strategy's newest finished run, by the numbers its entry in `GET /runs` carries."""

    run_id: int
    trades: int | None
    return_pct: float | None
    annual_return_pct: float | None
    sharpe: float | None
    finished_at: datetime | None


class StrategyOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    archived_at: datetime | None
    latest_revision: int
    latest_author: Author
    changed_at: datetime = Field(description="when the latest revision was saved")
    symbol: str
    timeframe: str
    trials: int = Field(description="finished runs of every revision — what was tried, the count overfitting is judged by")
    conversation_id: int | None = Field(
        description="the conversation this strategy is written in — an id in the agent's sessions, never read here"
    )
    group: str | None = Field(description="one group or none; compared without the case")
    status: Status = Field(description="the operator's description of where it stands — nothing acts on it")
    tags: list[str]
    origin: OriginKind = Field(description="who created it — set then, never changed")
    origin_automation: str | None = Field(description="the automation's name when the origin is `automation`")
    origin_run_id: int | None = Field(description="the automation's run when the origin is `automation`")
    latest_run: LatestRunOut | None = Field(description="null until a run of the strategy is done")


class LabelsIn(BaseModel):
    """Every field left out stays as it is; tags are added and taken away, never replaced."""

    model_config = ConfigDict(extra="forbid")

    strategy_ids: list[Annotated[int, Field(ge=1, le=2**63 - 1)]] = Field(min_length=1, max_length=MAX_STRATEGIES)
    group: str | None = Field(default=None, description=f"at most {MAX_GROUP} characters; an empty one takes it away")
    status: Status | None = None
    add_tags: list[str] = Field(default_factory=list, max_length=MAX_TAGS)
    remove_tags: list[str] = Field(default_factory=list, max_length=MAX_TAGS)


class SummarySectionOut(BaseModel):
    title: str
    lines: list[str]


class SummaryOut(BaseModel):
    """The document read back in Polish from the document alone, never from a model (`strategies-documents`)."""

    name: str
    sections: list[SummarySectionOut]
    hypothesis: str = Field(description="the author's, verbatim")
    notes: str = Field(description="the author's assumptions, verbatim")


class RevisionOut(BaseModel):
    strategy_id: int
    n: int
    document: dict
    content_hash: str
    schema_version: int
    author: Author
    created_at: datetime
    summary: SummaryOut | None = Field(description="null only for a document this engine can no longer read")
    execution: str | None = Field(
        description="the series fills are settled on: the timeframe, or MINUTE for stops, targets and non-market "
        "orders; null as the summary is"
    )


class RevisionEntryOut(BaseModel):
    n: int
    author: Author
    created_at: datetime
    content_hash: str


class ChangeOut(BaseModel):
    path: str = Field(description="where in the document, as a problem names it: `entries[0].when`")
    kind: Literal["added", "removed", "changed"]
    before: Any = Field(description="null when added")
    after: Any = Field(description="null when removed")


class ChangesOut(BaseModel):
    strategy_id: int
    n: int
    against: int | None = Field(description="the revision compared with; null when `n` is the first and none was named")
    changes: list[ChangeOut]


class ConflictOut(BaseModel):
    detail: str
    latest_revision: int


class CostProfileOut(BaseModel):
    symbol: str
    costs: CostModel
    updated_at: datetime
    source: Literal["operator", "broker"] = Field(description="who set the values: typed by the operator, or read off the broker")
    fetched_at: datetime | None = Field(description="when the broker was asked; null for the operator's values")
    broker: dict[str, Any] | None = Field(
        description="the broker's own numbers the costs were converted from — bid, ask, overnight rates in its unit and "
        "the moment of its charge; null for the operator's values"
    )


class MarginIn(BaseModel):
    margin_factor: float = Field(gt=0, le=1, description="the deposit as a fraction of the position's value: 0.05 is 5%")


class MarginOut(BaseModel):
    symbol: str
    margin_factor: float = Field(description="the deposit as a fraction of the position's value")
    source: Literal["operator", "broker"]
    broker: dict[str, Any] | None = Field(description="the broker's own number and unit; null for the operator's value")
    updated_at: datetime


class DraftOut(BaseModel):
    strategy_id: int | None = Field(description="null for the new strategy not saved yet")
    document: dict[str, Any] = Field(description="as the agent put it — not necessarily valid")
    seq: int = Field(description="new with every draft, also one carrying the same document")
    updated_at: datetime


class ConversationIn(BaseModel):
    conversation_id: int | None = Field(ge=1, le=2**63 - 1, description="null forgets the conversation")


class StrategyDetailOut(StrategyOut):
    revision: RevisionOut = Field(description="the latest revision")


class SavedOut(BaseModel):
    strategy_id: int
    revision: int
    created: bool = Field(description="false when the content equalled the latest revision, which is then the answer")


class ValidationOut(BaseModel):
    valid: bool
    problems: list[ProblemOut]
    summary: SummaryOut | None = Field(default=None, description="present when the document is valid")
    execution: str | None = Field(default=None, description="the series fills are settled on, when the document is valid")


class FunctionOut(BaseModel):
    name: str
    signature: str
    description: str
    places: list[str] | None = Field(description="where in a document it may stand; null is everywhere")


class IndicatorOut(BaseModel):
    id: str
    signature: str
    lines: list[str]


class LanguageOut(BaseModel):
    schema_version: int
    sections: list[str]
    constructions: list[str]
    series: dict[str, str]
    time: dict[str, str]
    constants: dict[str, float]
    position: dict[str, str] = Field(description="the open position — in exits only")
    history: dict[str, str] = Field(description="closed trades — anywhere but a `let`")
    resolutions: list[str]
    sessions: dict[str, str] = Field(description="the names a session function takes, with their zone and hours")
    functions: list[FunctionOut]
    indicators: list[IndicatorOut] | None = Field(
        description="the archive's line indicators as functions; null when the archive did not answer"
    )
    max_bars: int


class TradeOut(BaseModel):
    seq: int
    side: Literal["long", "short"]
    entry_time: datetime
    entry_price: float
    exit_time: datetime
    exit_price: float
    units: float
    initial_stop: float | None = Field(description="null without a stop")
    result_r: float | None = Field(description="null without a stop")
    result_money: float
    result_pct: float | None = Field(description="of the equity at entry; null for a run before engine version 3")
    mae_pct: float | None = Field(description="the deepest open loss, of the equity at entry; null before engine version 3")
    costs: dict
    exit_reason: Literal["stop", "target", "trail", "when", "max_bars", "out_of_capital", "end_of_range"]
    pessimistic: bool


class TradesPageOut(BaseModel):
    run_id: int
    total: int
    trades: list[TradeOut]


class QueueOut(BaseModel):
    queued: int
    running: int


class HealthOut(BaseModel):
    database: Literal["reachable"]
    queue: QueueOut
    max_execution_bars: int = Field(
        description="the most candles of its execution series one run may cover — a run form says it before sending"
    )
