"""The wire shapes of the REST contract. A rule is written and read in the same shape, so the terminal's form and its
list are one type; a refusal names the fields at fault, so the form can put each reason beside its field."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Comparison = Literal["gt", "gte", "lt", "lte", "eq"]
FilterOp = Literal["eq", "ne", "in", "gt", "gte", "lt", "lte", "contains"]
Mode = Literal["once", "repeat"]
Author = Literal["operator", "agent"]

_VALUE_FIELDS = ("tool_name", "arguments", "field_path", "comparison", "threshold", "poll_interval_seconds")
_EVENT_FIELDS = ("event_type", "filter")


def _one_source(data: Any, kind: str, other: tuple[str, ...]) -> Any:
    """A rule watches a value or an event, never both: a body that carries the other kind's fields is refused naming both,
    instead of the extra half being dropped and the rule saved as something the operator did not mean."""
    if isinstance(data, dict):
        stray = [name for name in other if name in data]
        if stray:
            raise ValueError(
                f"a rule has one source: this one is a {kind} source, but it also carries {', '.join(stray)} of the other kind"
            )
    return data


class Defect(BaseModel):
    """One thing wrong with a rule, and the field it is wrong in (a dotted path into the rule as written)."""

    field: str
    message: str


class Problem(BaseModel):
    """One refusal shape for every route. `defects` is filled when a rule was refused for what it says."""

    detail: str
    defects: list[Defect] = Field(default_factory=list)


class FilterTerm(BaseModel):
    """One comparison of an event's attribute with a value. A rule's filter is all of its terms at once."""

    attribute: str
    op: FilterOp
    value: bool | float | str | list[str]


class ConditionSource(BaseModel):
    """A value the tool surface can be asked for, compared with a number. `threshold` is a string for the reason every
    unrescalable number here is."""

    kind: Literal["condition"] = "condition"
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    field_path: str
    comparison: Comparison
    threshold: str
    poll_interval_seconds: int = 60

    @model_validator(mode="before")
    @classmethod
    def _not_also_an_event(cls, data: Any) -> Any:
        return _one_source(data, "condition (a value)", _EVENT_FIELDS)

    @field_validator("tool_name", "field_path")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()

    @field_validator("threshold")
    @classmethod
    def _is_a_number(cls, value: str) -> str:
        try:
            return str(Decimal(value))
        except InvalidOperation as err:
            raise ValueError(f"not a number: {value!r}") from err


class EventSource(BaseModel):
    """Something another package announced, narrowed by its attributes."""

    kind: Literal["event"] = "event"
    event_type: str
    filter: list[FilterTerm] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _not_also_a_value(cls, data: Any) -> Any:
        return _one_source(data, "event", _VALUE_FIELDS)

    @field_validator("event_type")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()


Source = Annotated[ConditionSource | EventSource, Field(discriminator="kind")]


class RuleIn(BaseModel):
    """What the operator submits to create a rule or replace one. Empty `template` and a missing `cooldown_seconds` take
    the default of the rule's kind, which is why they are not required."""

    name: str = Field(min_length=1, max_length=80)
    source: Source
    # The Telegram recipient, or `None` for a rule that tells through push alone. A rule with neither is refused.
    destination: str | None = None
    # The @name of the bot to tell through. Empty means the recipient's only bot, which is what every rule written before
    # a recipient could have several means.
    bot: str | None = None
    # Also tell the operator's phone. Independent of Telegram: a rule may use either or both.
    push_enabled: bool = False
    alarm: bool = Field(
        default=False,
        description="ring the phone like an alarm clock, through the silent switch and Focus; only with push_enabled",
    )
    template: str = ""
    cooldown_seconds: int | None = Field(default=None, ge=0)
    mode: Mode = "repeat"
    max_per_hour: int | None = Field(default=None, ge=1)
    enabled: bool = True
    # An automation to start each time the rule goes off — a third channel beside Telegram and push. A rule that only
    # starts one is a rule that tells somebody something.
    automation: str | None = Field(default=None, max_length=64)
    automation_input: dict[str, str] = Field(
        default_factory=dict,
        description="each input field of the automation as a template over the slots the message can use, e.g. {\"url\": \"{url}\"}",
    )

    @field_validator("automation")
    @classmethod
    def _automation_blank_is_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None

    @field_validator("bot")
    @classmethod
    def _bot_without_at(cls, value: str | None) -> str | None:
        cleaned = (value or "").strip().lstrip("@")
        return cleaned or None

    @field_validator("name")
    @classmethod
    def _stripped(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped

    @field_validator("destination")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None


class DraftIn(BaseModel):
    sentence: str = Field(min_length=3, max_length=1000)
    # With a rule's id the sentence is a change to that rule, and the draft is the rule as it would then stand.
    rule_id: int | None = None
    # The form's push switch. On, a sentence that names no recipient is a push-only rule rather than a rule telling nobody.
    push_enabled: bool = False


class DraftOut(BaseModel):
    """A proposal. `rule` is what the form is filled with, `defects` is everything wrong with it as it stands — the
    sentence's own problems and the same refusals a saved rule would meet — and nothing is stored."""

    understood: str
    rule: RuleIn | None
    defects: list[Defect]
    notes: list[str]


class RulePatch(BaseModel):
    enabled: bool


class RuleOut(BaseModel):
    id: int
    name: str
    source: Source
    destination: str | None
    bot: str | None
    push_enabled: bool
    alarm: bool
    template: str
    cooldown_seconds: int
    mode: Mode
    max_per_hour: int | None
    enabled: bool
    disabled_reason: str | None
    # What is wrong with the rule now, and was not when it was written: the recipient is gone, or a new schema took the
    # attribute it filters on. Empty is a rule that can work.
    defects: list[Defect]
    created_by: Author = Field(description="who made the rule: the operator on a screen, or an agent through a tool")
    updated_by: Author = Field(description="who wrote it last — made, changed, switched")
    created_at: datetime
    updated_at: datetime
    # `None` until the first look, and `None` again whenever the value could not be had — a third value, not a `false`.
    last_result: bool | None
    last_value: float | None = Field(default=None, description="the last number a value rule read; kept through a look that read none")
    last_value_at: datetime | None = None
    checked_on_save: str | None = Field(
        default=None, description="only in the answer to a save: why the value could not be read then — the rule was saved anyway"
    )
    last_checked_at: datetime | None
    last_fired_at: datetime | None
    next_check_at: datetime | None
    automation: str | None = None
    automation_input: dict[str, str] = Field(default_factory=dict)


class ToolOut(BaseModel):
    name: str
    description: str
    source: str = Field(description="which package's tool surface offers it")
    arguments: dict[str, Any] = Field(description="the tool's input schema, as the tool publishes it")
    number_fields: list[str] = Field(
        description="the paths into its answer that hold a number — the only ones a rule can compare"
    )


class EventTypeIn(BaseModel):
    description: str = Field(min_length=1)
    schema_: dict[str, Any] = Field(alias="schema", description="JSON Schema of the attributes an event of this type carries")

    model_config = {"populate_by_name": True}


class EventTypeOut(BaseModel):
    name: str
    description: str
    schema_: dict[str, Any] = Field(alias="schema")
    announced_by: str | None
    last_announced_at: datetime
    # The values a text attribute has had in the events kept — only for the attributes whose schema asks for it
    # (`"x-seen-values": true`), which are the ones with a handful of values worth choosing between.
    seen: dict[str, list[str]] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class EventIn(BaseModel):
    """Something that happened, as the package it happened in reports it. `source_key` is the producer's own name for this
    occurrence (a film's id, a post's id): the same key published twice is one event, so a producer may retry until it hears yes."""

    type: str = Field(min_length=1)
    source_key: str = Field(min_length=1, max_length=200)
    attributes: dict[str, Any] = Field(default_factory=dict)
    # The message the producer would send on its own, ready — what a rule that writes no template of its own says.
    text: str = Field(min_length=1, max_length=16_000)


class EventAccepted(BaseModel):
    id: int
    # `True` when this occurrence had been published before; nothing new was decided about it.
    duplicate: bool
    # How many rules went off because of it.
    fires: int


class FireOut(BaseModel):
    at: datetime
    state: Literal["pending", "delivered", "refused", "abandoned", "throttled", "undeliverable"]
    reason: str | None
    text: str
    # `None` when the rule had no push; otherwise how it went, apart from the Telegram `state` above.
    push_state: Literal["pending", "delivered", "failed", "undeliverable"] | None = None
    push_reason: str | None = None
    # `None` when the rule starts no automation, or before it was asked; apart from Telegram and push like those two are.
    automation_state: Literal["started", "refused"] | None = None
    automation_run_id: int | None = None
    automation_reason: str | None = None


FireState = Literal["pending", "delivered", "refused", "abandoned", "throttled", "undeliverable"]
PushState = Literal["pending", "delivered", "failed", "undeliverable"]
AutomationState = Literal["started", "refused"]


class FireSummaryOut(BaseModel):
    """One line of the archive: every fire of every rule, whichever way it told."""

    id: int
    at: datetime
    # `None` once the rule is deleted; the name is the one it had when it went off.
    rule_id: int | None
    rule_name: str
    excerpt: str = Field(description="the start of the text, at most 200 characters")
    state: FireState
    push_state: PushState | None = None
    automation_state: AutomationState | None = None


class FireDetailOut(FireOut):
    """A fire whole: the text as it was sent, and the place it points at (`tradingcenter://chart/…`, `…/artifacts/…`)."""

    id: int
    rule_id: int | None
    rule_name: str
    target: str | None


class FirePageOut(BaseModel):
    items: list[FireSummaryOut]
    # The `before` of the next page; `None` on the last.
    next: int | None


class CheckOut(BaseModel):
    at: datetime
    outcome: Literal["unavailable", "refused", "cooldown"]
    reason: str


class HistoryOut(BaseModel):
    """What became of a rule lately, newest first: every time it went off and whether the message arrived, and every time it
    could not look at its value or crossed its level inside the cool-down."""

    fires: list[FireOut]
    checks: list[CheckOut]


class ClockOut(BaseModel):
    ran: bool
    age_seconds: float = Field(description="since the clock last finished a tick, or since it started if it has not")
    expected_seconds: float


class StateOut(BaseModel):
    """What the package cannot say through a list of rules: whether it is doing its job at all."""

    rules_enabled: int
    rules_disabled: int
    # Rules quiet for a reason that is not the market's: a recipient who is gone, a schema that took an attribute away.
    rules_with_defects: int
    # Fires that have not arrived yet and are still being tried.
    waiting_fires: int
    event_types: int
    # `False` when the process has no door to Telegram: rules are checked and fire, and nothing reaches a phone.
    delivering: bool
    # `False` without ALERTS_OPENAI_API_KEY.
    drafting: bool
    # `False` when the process hands this package no tools: value rules cannot be looked at.
    reading_values: bool
    # `False` without all four ALERTS_APNS_* settings: rules may ask for push, and each fire says it could not be sent.
    pushing: bool
    clock: ClockOut


class DeviceIn(BaseModel):
    token: str = Field(min_length=32, max_length=200, pattern=r"^[0-9a-fA-F]+$", description="the APNs device token, hex")
    environment: Literal["sandbox", "production"]
    app_version: str = Field(min_length=1, max_length=40)


class DeviceOut(BaseModel):
    id: int
    environment: Literal["sandbox", "production"]
    app_version: str
    last_seen_at: datetime


class DestinationOut(BaseModel):
    name: str
    bot: str
    receives: bool


class AutomationChoiceOut(BaseModel):
    """An automation a rule may start, and what its input takes."""

    name: str
    enabled: bool
    fields: list[str]
    required: list[str] = Field(description="the fields it cannot run without: the rule's input must fill each")


class CatalogOut(BaseModel):
    """Everything a rule can be made of, in one read: the form is built from this and nothing is typed from memory."""

    tools: list[ToolOut]
    event_types: list[EventTypeOut]
    destinations: list[DestinationOut]
    # `False` when the process has no door to Telegram: rules can be written, and nothing is delivered.
    gateway: bool
    min_interval_seconds: int
    # The pairs the archive follows, for the instrument field; empty where the archive cannot be asked.
    symbols: list[str]
    # `False` without ALERTS_OPENAI_API_KEY: the sentence box says why it is switched off.
    drafting: bool
    # `False` without all four ALERTS_APNS_* settings: a rule may ask for push, and nothing reaches a phone.
    pushing: bool
    # `False` where the automations package is not part of this process: a rule cannot start one.
    automating: bool = False
    automations: list[AutomationChoiceOut] = Field(default_factory=list)
    # The phones registered and not switched off — where a push goes. Zero is a push-only rule that tells nobody.
    devices: int
