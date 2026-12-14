"""The only door to this package's tables for strategies and their revisions. Nothing here updates a revision or deletes
anything: a revision is the next row, and a strategy is archived."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import asyncpg
from tc_runtime.db import Conn

from . import labels
from .document import SCHEMA_VERSION, Checked
from .labels import LabelChange, Origin
from .problems import Problem

Author = Literal["operator", "agent", "automation"]


class NotFound(Exception):
    pass


class NotTheRunsOwn(Exception):
    """A run of an automation writes only the strategies that automation created; nothing was written."""


class BudgetSpent(Exception):
    """A run of an automation asked for more than its budget allows; nothing was written."""


@dataclass(frozen=True)
class AutomationRun:
    """The run of an automation a write is made in the name of, with what is left of its budget to check."""

    run_id: int
    automation: str
    max_saves: int


# Two-key advisory lock, class for an automation run's budget: two of its tool calls at once take turns.
RUN_BUDGET_LOCK_CLASS = 8132
# The statuses that read as a decision to trade: the operator's alone, and a strategy carrying one is out of a run's reach.
OPERATORS_STATUSES = frozenset({"demo", "live"})


def _runs_own(strategy_id: int, origin_automation: str | None, status: str, automation: str) -> str | None:
    """Why a run of `automation` may not change this strategy; None when it may."""
    if origin_automation != automation:
        return (f"strategy {strategy_id} was not created by the automation {automation}; a run changes only its own "
                "automation's strategies")
    if status in OPERATORS_STATUSES:
        return f"strategy {strategy_id} is `{status}`, the operator's decision; a run no longer changes it"
    return None


async def _within_budget(conn: Conn, run: AutomationRun) -> None:
    await conn.execute("SELECT pg_advisory_xact_lock($1, $2)", RUN_BUDGET_LOCK_CLASS, run.run_id % 2**31)
    saved = await conn.fetchval(
        "SELECT count(*) FROM strategy_revisions WHERE automation_run_id = $1", run.run_id
    )
    if (saved or 0) >= run.max_saves:
        raise BudgetSpent(f"the run's budget of {run.max_saves} strategy saves (max_saves_per_automation_run) is spent")


class Conflict(Exception):
    """A save based on a revision that is no longer the latest: whoever saved in between would be silently undone."""

    def __init__(self, latest: int) -> None:
        super().__init__(latest)
        self.latest = latest


def decoded(value: Any) -> Any:
    """A `jsonb` column as the value it holds. asyncpg hands it back as text unless a codec says otherwise."""
    return json.loads(value) if isinstance(value, str) else value


@dataclass(frozen=True)
class Saved:
    strategy_id: int
    revision: int
    created: bool


async def create(
    pool: asyncpg.Pool,
    checked: Checked,
    author: Author,
    origin: Origin | None = None,
    *,
    run: AutomationRun | None = None,
    labels_at_birth: LabelChange | None = None,
) -> Saved:
    """`origin` is the author unless named. A run of an automation (`run`) saves within its budget, and its strategy is
    born with the labels it asked for."""
    origin = origin or Origin(author)
    async with pool.acquire() as conn, conn.transaction():
        if run is not None:
            await _within_budget(conn, run)
        strategy_id = await conn.fetchval(
            "INSERT INTO strategies (name, origin, origin_automation, origin_run_id) VALUES ($1, $2, $3, $4) RETURNING id",
            checked.document.name, origin.kind, origin.automation, origin.run_id,
        )
        await _insert_revision(conn, strategy_id, 1, checked, author, run)
        if labels_at_birth is not None and not labels_at_birth.empty:
            group = None if labels_at_birth.group is None else await _spelled(conn, labels_at_birth.group, [strategy_id])
            await conn.execute(
                "UPDATE strategies SET label_group = $2, status = coalesce($3, status), tags = $4 WHERE id = $1",
                strategy_id,
                group,
                labels_at_birth.status,
                labels.tags_after([], labels_at_birth),
            )
        if run is None:
            # The new strategy's draft became this strategy; left, it would come back the next time "new" is opened.
            await conn.execute("DELETE FROM strategy_drafts WHERE strategy_id IS NULL")
    return Saved(strategy_id, 1, True)


async def save_revision(
    pool: asyncpg.Pool,
    strategy_id: int,
    checked: Checked,
    author: Author,
    based_on: int | None = None,
    *,
    run: AutomationRun | None = None,
) -> Saved:
    """The next revision, or the latest one unchanged when the content is the same. The strategy's row is locked for the
    length of it, so two saves at once take numbers one after the other instead of the same one. `based_on`, when given,
    is the revision the change was made to; a different latest one is a `Conflict` (design D3)."""
    async with pool.acquire() as conn, conn.transaction():
        found = await conn.fetchrow(
            "SELECT origin_automation, status FROM strategies WHERE id = $1 FOR UPDATE", strategy_id
        )
        if found is None:
            raise NotFound(strategy_id)
        if run is not None:
            if (why := _runs_own(strategy_id, found["origin_automation"], found["status"], run.automation)) is not None:
                raise NotTheRunsOwn(why)
            await _within_budget(conn, run)
        # A save ends the draft, whether or not the content was new: the editor now shows what is saved.
        await conn.execute("DELETE FROM strategy_drafts WHERE strategy_id = $1", strategy_id)
        latest = await conn.fetchrow(
            "SELECT n, content_hash FROM strategy_revisions WHERE strategy_id = $1 ORDER BY n DESC LIMIT 1", strategy_id
        )
        if latest is not None and latest["content_hash"] == checked.hash:
            return Saved(strategy_id, latest["n"], False)
        if based_on is not None and latest is not None and latest["n"] != based_on:
            raise Conflict(latest["n"])
        n = 1 if latest is None else latest["n"] + 1
        await _insert_revision(conn, strategy_id, n, checked, author, run)
        await conn.execute("UPDATE strategies SET name = $2 WHERE id = $1", strategy_id, checked.document.name)
    return Saved(strategy_id, n, True)


async def _insert_revision(
    conn: Conn, strategy_id: int, n: int, checked: Checked, author: Author, run: AutomationRun | None = None
) -> None:
    await conn.execute(
        "INSERT INTO strategy_revisions (strategy_id, n, document, content_hash, schema_version, author, "
        "automation_run_id) VALUES ($1, $2, $3::jsonb, $4, $5, $6, $7)",
        strategy_id, n, json.dumps(checked.canonical), checked.hash, SCHEMA_VERSION, author,
        None if run is None else run.run_id,
    )


# The latest finished run is the one `GET /runs` lists first among the strategy's done ones, read off the same headline,
# so the two never disagree; `runs_by_strategy` walks a strategy's runs newest first and stops at the first done one.
_SUMMARY = """
    SELECT s.id, s.name, s.created_at, s.archived_at, r.n AS latest_revision, r.author AS latest_author,
           r.created_at AS changed_at, r.document->>'symbol' AS symbol, r.document->>'timeframe' AS timeframe,
           (SELECT count(*) FROM runs u WHERE u.strategy_id = s.id AND u.status = 'done') + s.deleted_trials AS trials,
           s.conversation_id, s.label_group, s.status, s.tags, s.origin, s.origin_automation, s.origin_run_id,
           d.id AS run_id, d.headline AS run_headline, d.finished_at AS run_finished_at
    FROM strategies s
    CROSS JOIN LATERAL (
        SELECT n, author, created_at, document FROM strategy_revisions
        WHERE strategy_id = s.id ORDER BY n DESC LIMIT 1
    ) r
    LEFT JOIN LATERAL (
        SELECT id, headline, finished_at FROM runs
        WHERE strategy_id = s.id AND status = 'done' ORDER BY queued_at DESC, id DESC LIMIT 1
    ) d ON true
"""


@dataclass(frozen=True)
class LatestRun:
    run_id: int
    trades: int | None
    return_pct: float | None
    annual_return_pct: float | None
    sharpe: float | None
    finished_at: datetime | None


@dataclass(frozen=True)
class Summary:
    id: int
    name: str
    created_at: datetime
    archived_at: datetime | None
    latest_revision: int
    latest_author: str
    changed_at: datetime
    symbol: str
    timeframe: str
    trials: int
    conversation_id: int | None
    group: str | None
    status: str
    tags: list[str]
    origin: str
    origin_automation: str | None
    origin_run_id: int | None
    latest_run: LatestRun | None


def _latest_run(row: asyncpg.Record) -> LatestRun | None:
    if row["run_id"] is None:
        return None
    headline = decoded(row["run_headline"]) or {}
    return LatestRun(
        row["run_id"], headline.get("trades"), headline.get("return_pct"), headline.get("annual_return_pct"),
        headline.get("sharpe"), row["run_finished_at"],
    )


def _summary(row: asyncpg.Record) -> Summary:
    return Summary(
        row["id"], row["name"], row["created_at"], row["archived_at"], row["latest_revision"], row["latest_author"],
        row["changed_at"], row["symbol"], row["timeframe"], row["trials"], row["conversation_id"], row["label_group"],
        row["status"], list(row["tags"]), row["origin"], row["origin_automation"], row["origin_run_id"],
        _latest_run(row),
    )


@dataclass(frozen=True)
class Filter:
    """Every field given narrows the list; together they narrow it jointly. `name` is a piece of the name."""

    group: str | None = None
    status: str | None = None
    tag: str | None = None
    origin: str | None = None
    symbol: str | None = None
    name: str | None = None

    def where(self) -> tuple[list[str], list[object]]:
        conditions: list[str] = []
        args: list[object] = []

        def add(sql: str, value: str | None) -> None:
            # A blank value narrows nothing: a model passes "" for a parameter it means to leave out.
            if value is None or not value.strip():
                return
            args.append(value.strip())
            conditions.append(sql.replace("?", f"${len(args)}"))

        add("lower(s.label_group) = lower(?)", self.group)
        add("s.status = ?", self.status)
        add("? = ANY(s.tags)", None if self.tag is None else labels.tag(self.tag))
        add("s.origin = ?", self.origin)
        add("r.document->>'symbol' = ?", self.symbol)
        # strpos rather than LIKE: a `%` or `_` the operator types is a character, not a wildcard.
        add("strpos(lower(s.name), lower(?)) > 0", self.name)
        return conditions, args


async def list_strategies(conn: Conn, *, archived: bool = False, where: Filter | None = None) -> list[Summary]:
    """The default list leaves archived strategies out; `archived=True` lists only them."""
    conditions, args = (where or Filter()).where()
    conditions.insert(0, "s.archived_at IS NOT NULL" if archived else "s.archived_at IS NULL")
    # Last changed first: the strategy the agent just revised is the one the operator is looking for.
    rows = await conn.fetch(
        f"{_SUMMARY} WHERE {' AND '.join(conditions)} ORDER BY r.created_at DESC, s.id DESC", *args
    )
    return [_summary(row) for row in rows]


async def groups_in_use(conn: Conn) -> list[tuple[str, int]]:
    """Every group on any strategy, archived ones included — a name in use is a name to reuse — with how many carry it."""
    rows = await conn.fetch(
        "SELECT min(label_group) AS name, count(*) AS n FROM strategies WHERE label_group IS NOT NULL "
        "GROUP BY lower(label_group) ORDER BY lower(label_group)"
    )
    return [(row["name"], row["n"]) for row in rows]


GROUP_LOCK_CLASS = 8130


async def _spelled(conn: Conn, group: str, relabelled: Sequence[int]) -> str | None:
    """The spelling a group takes: one already in use but for the case wins, unless only `relabelled` carry it. Held to
    the commit, so two writes of one group in two spellings take turns; the two-key form never meets the migration lock."""
    name = labels.group_name(group)
    if name is None:
        return None
    await conn.execute("SELECT pg_advisory_xact_lock($1, hashtext(lower($2)))", GROUP_LOCK_CLASS, name)
    in_use: str | None = await conn.fetchval(
        "SELECT label_group FROM strategies WHERE lower(label_group) = lower($1) AND id <> ALL($2::bigint[]) "
        "AND archived_at IS NULL LIMIT 1",
        name, list(relabelled),
    )
    return in_use or name


class LabelsRefused(Exception):
    """Nothing was written: `missing` strategies do not exist, `problems` name the strategy and the rule it would break."""

    def __init__(self, missing: list[int], problems: list[Problem]) -> None:
        super().__init__("labels refused")
        self.missing, self.problems = missing, problems

    def all_problems(self) -> list[Problem]:
        return [Problem("strategy_ids", f"strategy {i} does not exist") for i in self.missing] + self.problems


async def set_labels(
    conn: Conn, strategy_ids: Sequence[int], change: LabelChange, *, owner: str | None = None
) -> list[Summary]:
    """All of them or none. A group spelled like one already in use, but for the case, takes that one's spelling — unless
    every strategy carrying it is among those relabelled, which is how a group is renamed. Archived strategies do not
    decide the spelling: the screen cannot select them, so they would make a rename impossible. `owner`: only strategies
    that automation created."""
    async with conn.transaction():
        rows = await conn.fetch(
            "SELECT id, name, tags, origin_automation, status FROM strategies WHERE id = ANY($1::bigint[]) ORDER BY id "
            "FOR UPDATE",
            list(strategy_ids),
        )
        found = {row["id"]: row for row in rows}
        missing = [i for i in strategy_ids if i not in found]
        if missing:
            raise LabelsRefused(missing, [])
        if owner is not None and (
            refused := [why for i, row in found.items()
                        if (why := _runs_own(i, row["origin_automation"], row["status"], owner)) is not None]
        ):
            raise NotTheRunsOwn("; ".join(refused))
        tags = {i: labels.tags_after(row["tags"], change) for i, row in found.items()}
        problems = [p for i, row in found.items() if (p := labels.too_many_tags(i, row["name"], tags[i])) is not None]
        if problems:
            raise LabelsRefused([], problems)
        group = None if change.group is None else await _spelled(conn, change.group, strategy_ids)
        await conn.execute(
            "UPDATE strategies SET label_group = CASE WHEN $2 THEN $3 ELSE label_group END, "
            "status = coalesce($4, status) WHERE id = ANY($1::bigint[])",
            list(strategy_ids), change.group is not None, group, change.status,
        )
        if change.add_tags or change.remove_tags:
            await conn.executemany(
                "UPDATE strategies SET tags = $2 WHERE id = $1", [(i, t) for i, t in tags.items()]
            )
        changed = await conn.fetch(f"{_SUMMARY} WHERE s.id = ANY($1::bigint[]) ORDER BY s.id", list(strategy_ids))
    return [_summary(row) for row in changed]


async def get_strategy(conn: Conn, strategy_id: int) -> Summary:
    row = await conn.fetchrow(f"{_SUMMARY} WHERE s.id = $1", strategy_id)
    if row is None:
        raise NotFound(strategy_id)
    return _summary(row)


@dataclass(frozen=True)
class Revision:
    strategy_id: int
    n: int
    document: dict[str, Any]
    content_hash: str
    schema_version: int
    author: str
    created_at: datetime


async def get_revision(conn: Conn, strategy_id: int, n: int | None = None) -> Revision:
    """Revision `n`, or the latest one."""
    row = await conn.fetchrow(
        "SELECT * FROM strategy_revisions WHERE strategy_id = $1 AND ($2::integer IS NULL OR n = $2) "
        "ORDER BY n DESC LIMIT 1",
        strategy_id, n,
    )
    if row is None:
        raise NotFound((strategy_id, n))
    return Revision(
        row["strategy_id"], row["n"], decoded(row["document"]), row["content_hash"], row["schema_version"],
        row["author"], row["created_at"],
    )


@dataclass(frozen=True)
class RevisionEntry:
    n: int
    author: str
    created_at: datetime
    content_hash: str


async def list_revisions(conn: Conn, strategy_id: int) -> list[RevisionEntry]:
    """Newest first, without documents. `NotFound` for a strategy that does not exist, never an empty list."""
    rows = await conn.fetch(
        "SELECT n, author, created_at, content_hash FROM strategy_revisions WHERE strategy_id = $1 ORDER BY n DESC",
        strategy_id,
    )
    if not rows:
        raise NotFound(strategy_id)
    return [RevisionEntry(row["n"], row["author"], row["created_at"], row["content_hash"]) for row in rows]


async def set_conversation(conn: Conn, strategy_id: int, conversation_id: int | None) -> Summary:
    """Which conversation the strategy is written in — not a revision, and not a trial."""
    found = await conn.fetchval(
        "UPDATE strategies SET conversation_id = $2 WHERE id = $1 RETURNING id", strategy_id, conversation_id
    )
    if found is None:
        raise NotFound(strategy_id)
    return await get_strategy(conn, strategy_id)


async def set_archived(conn: Conn, strategy_id: int, archived: bool) -> Summary:
    found = await conn.fetchval(
        "UPDATE strategies SET archived_at = CASE WHEN $2 THEN coalesce(archived_at, now()) END "
        "WHERE id = $1 RETURNING id",
        strategy_id, archived,
    )
    if found is None:
        raise NotFound(strategy_id)
    return await get_strategy(conn, strategy_id)
