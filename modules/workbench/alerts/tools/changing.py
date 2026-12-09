"""The tools that write rules (`alerts-rules`, "Reguły zmienia operator i agent rozmowy, nigdy zespół"): the same writes the
operator makes on a screen, with the same checks, written as the agent's. Each one tells the operator's phone what was
done. Never on a team's surface (`mcp_app.TEAM_TOOLS`): a team runs without the operator and reads strangers' text."""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from .. import notice, writing
from ..contract import RuleIn
from ._shared import ToolContext
from .reading import describe

WRITES = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False)
# A rule removed is gone, with no undo; what it told stays in the archive.
DELETES = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False)


class WrittenOut(BaseModel):
    rule_id: int
    name: str
    watches: str
    enabled: bool
    value_now: float | None = Field(default=None, description="what a value rule read as it was saved")
    not_read: str | None = Field(default=None, description="why the value could not be read then; the rule was saved anyway")
    operator_told: str


class DeletedOut(BaseModel):
    rule_id: int
    name: str
    operator_told: str


def _refusal(err: writing.Refused) -> ToolError:
    """Every reason, each with the field it belongs to — what the form would have put beside each field."""
    if not err.defects:
        return ToolError(err.detail)
    defects = [{"field": defect.field, "message": defect.message} for defect in err.defects]
    return ToolError(json.dumps({"detail": err.detail, "defects": defects}, ensure_ascii=False))


async def _answer(ctx: ToolContext, done: writing.Written, what: str) -> WrittenOut:
    row = done.row
    look = done.look
    told = await notice.agent_wrote(ctx._state, what=what, name=row["name"], rule_id=row["id"])  # pyright: ignore[reportPrivateUsage]
    return WrittenOut(
        rule_id=row["id"],
        name=row["name"],
        watches=describe(row),
        enabled=row["enabled"],
        value_now=None if look is None else look.value,
        not_read=None if look is None or look.value is not None else look.reason,
        operator_told=told,
    )


def register(mcp: FastMCP, ctx: ToolContext) -> None:
    @mcp.tool(annotations=WRITES)
    async def create_alert_rule(rule: RuleIn) -> WrittenOut:
        """Saves a new notification rule, switched on at once, and pushes the operator a note that you did. Only when the
        operator asked for an alert; tell them what was saved. A price against an indicator is a value rule over
        `formula_value` (e.g. arguments {symbol, resolution, formula: "abs(close - ema(12))"}, field_path "value",
        comparison "lte", threshold "20"). A price against a drawing on the chart is a value rule over `drawing_distance`
        ({symbol, drawing_id} from list_chart_drawings; field_path abs_distance, distance, above or inside). A rule may also
        start an automation each time it goes off (`automation`, its input as templates such as {"url": "{url}"}), with or
        without telling anyone. Refused with every defect and its field when the rule could not work."""
        try:
            done = await writing.create(ctx._state, rule, by="agent")  # pyright: ignore[reportPrivateUsage]
        except writing.Refused as err:
            raise _refusal(err) from None
        return await _answer(ctx, done, "created")

    @mcp.tool(annotations=WRITES)
    async def replace_alert_rule(rule_id: int, rule: RuleIn) -> WrittenOut:
        """Replaces a rule whole — any rule, the operator's too — with `rule` (from alert_rules, or the `rule` of
        propose_alert_change), and pushes the operator a note. Only a change the operator asked for."""
        try:
            done = await writing.replace(ctx._state, rule_id, rule, by="agent")  # pyright: ignore[reportPrivateUsage]
        except writing.Refused as err:
            raise _refusal(err) from None
        return await _answer(ctx, done, "replaced")

    @mcp.tool(annotations=WRITES)
    async def switch_alert_rule(rule_id: int, enabled: bool) -> WrittenOut:
        """Switches a rule on or off, and pushes the operator a note."""
        try:
            done = await writing.switch(ctx._state, rule_id, enabled, by="agent")  # pyright: ignore[reportPrivateUsage]
        except writing.Refused as err:
            raise _refusal(err) from None
        return await _answer(ctx, done, "enabled" if enabled else "disabled")

    @mcp.tool(annotations=DELETES)
    async def delete_alert_rule(rule_id: int, name: str) -> DeletedOut:
        """Removes a rule for good and pushes the operator a note; what it already told stays in the archive of alerts.
        `name` must be the rule's own name as alert_rules gives it, or nothing is removed. Only when the operator asked
        for this rule to go."""
        try:
            row = await writing.delete(ctx._state, rule_id, name=name)  # pyright: ignore[reportPrivateUsage]
        except writing.Refused as err:
            raise _refusal(err) from None
        told = await notice.agent_wrote(ctx._state, what="deleted", name=row["name"], rule_id=None)  # pyright: ignore[reportPrivateUsage]
        return DeletedOut(rule_id=rule_id, name=row["name"], operator_told=told)
