"""The one way a rule is written, switched or removed (`alerts-rules`): by the operator through REST and by an agent
through a tool, with the same checks, the same refusals and only the author told apart. The entry point decides the
author — the REST routes admit only the operator's applications, and a tool is always an agent's hand."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime

import asyncpg

from . import conditions, known, store
from .automations import AutomationsUnreachable
from .catalog import ToolSource
from .conditions import Look
from .contract import Author, ConditionSource, Defect, RuleIn
from .gateway import GatewayUnreachable
from .reach import Reach
from .routers import deps
from .validation import validate


class Refused(Exception):
    """A write that did not happen, with the HTTP code a route answers it with and every reason at once."""

    def __init__(self, code: int, detail: str, defects: list[Defect] | None = None) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.defects = defects or []


@dataclass(frozen=True)
class Written:
    row: asyncpg.Record
    recipients: Reach | None
    # The look made before saving a value rule: what it read, or why it read nothing. `None` for an event rule.
    look: Look | None = None


async def trial(tools: ToolSource | None, rule: RuleIn) -> tuple[list[Defect], Look | None]:
    """One look at a value rule before it is saved. A tool that refuses the call refuses the rule — a formula it cannot
    read or a pair nobody collects is a rule that is always quiet; a tool that is down or a closed market is not."""
    source = rule.source
    if not isinstance(source, ConditionSource):
        return [], None
    seen = await conditions.look(
        tools,
        tool_name=source.tool_name,
        arguments=source.arguments,
        field_path=source.field_path,
        comparison=source.comparison,
        threshold=float(source.threshold),
    )
    if seen.outcome == "refused":
        return [Defect(field="source.arguments", message=readable(seen.reason or "the tool refused the call"))], seen
    return [], seen


def readable(reason: str) -> str:
    """A refusal that came back as the tool's JSON (a detail and its problems) as one line a person reads."""
    prefix, _, rest = reason.partition(": ")
    try:
        said = json.loads(rest)
    except ValueError:
        return reason
    if not isinstance(said, dict) or "detail" not in said:
        return reason
    problems = [
        f"{p.get('message')}" + (f" (column {p['column']})" if p.get("column") else "") + (f" — {p['hint']}" if p.get("hint") else "")
        for p in said.get("problems") or []
        if isinstance(p, dict)
    ]
    return f"{prefix}: {said['detail']}" + (f": {'; '.join(problems)}" if problems else "")


async def create(state, rule: RuleIn, *, by: Author) -> Written:
    recipients, look = await _checked(state, rule)
    now = datetime.now(UTC)
    async with deps.connection(state.pool) as conn:
        row = await store.insert_rule(conn, rule, created_by=by, now=now)
        row = await _with_value(conn, row, look, now)
    return Written(row, recipients, look)


async def replace(state, rule_id: int, rule: RuleIn, *, by: Author) -> Written:
    await _existing(state, rule_id)
    recipients, look = await _checked(state, rule)
    now = datetime.now(UTC)
    async with deps.connection(state.pool) as conn:
        row = await store.replace_rule(conn, rule_id, rule, by=by, now=now)
        if row is None:
            raise Refused(404, f"there is no rule {rule_id}")
        row = await _with_value(conn, row, look, now)
    return Written(row, recipients, look)


async def switch(state, rule_id: int, enabled: bool, *, by: Author) -> Written:
    recipients = await known.recipients_if_possible(state)
    async with deps.connection(state.pool) as conn:
        row = await store.set_enabled(conn, rule_id, enabled, by=by, now=datetime.now(UTC))
    if row is None:
        raise Refused(404, f"there is no rule {rule_id}")
    return Written(row, recipients)


async def delete(state, rule_id: int, *, name: str | None = None) -> asyncpg.Record:
    """The rule as it was. With `name`, it must be the rule's own — an id copied from the wrong line removes nothing."""
    async with deps.connection(state.pool) as conn, conn.transaction():
        row = await store.get_rule(conn, rule_id)
        if row is None:
            raise Refused(404, f"there is no rule {rule_id}")
        if name is not None and name.strip() != row["name"]:
            raise Refused(409, f"rule {rule_id} is called {row['name']!r}, not {name.strip()!r}; nothing was removed")
        await store.delete_rule(conn, rule_id)
    return row


async def _existing(state, rule_id: int) -> None:
    async with deps.connection(state.pool) as conn:
        if await store.get_rule(conn, rule_id) is None:
            raise Refused(404, f"there is no rule {rule_id}")


async def _checked(state, rule: RuleIn) -> tuple[Reach | None, Look | None]:
    """The rule against everything that exists, then one look at its value — or the refusal naming each thing wrong. The
    look is made with no connection held: it may read another package, which reads its own database."""
    async with deps.connection(state.pool) as conn:
        try:
            everything = await known.known(state, conn)
        except GatewayUnreachable as err:
            raise Refused(503, f"{err} — the recipient could not be checked, so nothing was saved") from err
        except AutomationsUnreachable as err:
            raise Refused(503, f"{err} — the automation could not be checked, so nothing was saved") from err
    defects = validate(rule, everything)
    if defects:
        raise _refused(defects)
    tried, look = await trial(state.tools, rule)
    if tried:
        raise _refused(tried)
    return everything.destinations, look


async def _with_value(conn, row: asyncpg.Record, look: Look | None, now: datetime) -> asyncpg.Record:
    if look is None or look.value is None:
        return row
    return await store.record_value(conn, row["id"], look.value, now=now) or row


def _refused(defects: list[Defect]) -> Refused:
    more = f" (and {len(defects) - 1} more)" if len(defects) > 1 else ""
    return Refused(422, f"the rule cannot work as written: {defects[0].message}{more}", defects)
