"""Artifacts: documents a run or the operator's agent saved, appended and never changed, removed only by the operator.
The description and the body are two tables, so a list never reads a body."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

import asyncpg

from .html_check import html_problems, markdown_problems

Kind = Literal["html", "markdown"]
Author = Literal["run", "agent", "operator"]

MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_TITLE = 200
MAX_SUMMARY = 2000
MAX_URL = 2000
MAX_DRAWINGS = 500
COLLECTION = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SYMBOL = re.compile(r"^[A-Za-z0-9._-]{1,32}$")
MAX_PAGE = 100


class ArtifactRefused(ValueError):
    def __init__(self, reasons: list[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


class ArtifactNotFound(LookupError):
    pass


@dataclass(frozen=True)
class ChartDrawings:
    """The drawings a run left on a chart with this artifact, so the next run of the same automation removes exactly
    those and none of the operator's."""

    symbol: str
    ids: list[int]


@dataclass(frozen=True)
class ArtifactDraft:
    title: str
    kind: Kind
    collection: str
    body: str
    summary: str = ""
    source_url: str | None = None
    symbol: str | None = None
    chart_drawings: ChartDrawings | None = None
    run_id: int | None = None


def check(draft: ArtifactDraft) -> list[str]:
    """Every reason `draft` cannot be saved; empty when it can. The body is checked only once its size is in bounds."""
    reasons: list[str] = []
    if not draft.title.strip() or len(draft.title) > MAX_TITLE:
        reasons.append(f"the title must be non-empty and at most {MAX_TITLE} characters")
    if not COLLECTION.match(draft.collection):
        reasons.append(
            f"the collection {draft.collection!r} must be lower-case letters, digits and hyphens, at most 64 — "
            "a skill's name is the usual one"
        )
    if len(draft.summary) > MAX_SUMMARY:
        reasons.append(f"the summary may be at most {MAX_SUMMARY} characters")
    if draft.source_url is not None and (
        len(draft.source_url) > MAX_URL or not draft.source_url.lower().startswith(("http://", "https://"))
    ):
        reasons.append("the source address must be an http(s) URL of at most 2000 characters")
    if draft.symbol is not None and not SYMBOL.match(draft.symbol):
        reasons.append(f"the symbol {draft.symbol!r} is not an instrument's symbol")
    if draft.chart_drawings is not None:
        drawings = draft.chart_drawings
        if not SYMBOL.match(drawings.symbol):
            reasons.append(f"chart_drawings names {drawings.symbol!r}, which is not an instrument's symbol")
        if len(drawings.ids) > MAX_DRAWINGS or any(i < 1 for i in drawings.ids):
            reasons.append(f"chart_drawings holds at most {MAX_DRAWINGS} positive drawing ids")
    try:
        size = len(draft.body.encode("utf-8"))
    except UnicodeEncodeError:
        return [*reasons, "the body is not valid UTF-8 text"]
    if size > MAX_BODY_BYTES:
        return [*reasons, f"the body is {size} bytes; an artifact may be at most {MAX_BODY_BYTES} (2 MB)"]
    if not draft.body.strip():
        return [*reasons, "the body is empty"]
    problems = html_problems(draft.body) if draft.kind == "html" else markdown_problems(draft.body)
    return [*reasons, *(str(p) for p in problems)]


async def save(conn: asyncpg.Connection, draft: ArtifactDraft, author: Author, *, max_per_run: int) -> int:
    """A new artifact, always; its id. A run past its ceiling is refused, counted under a lock on the run's row so two
    saves of one run cannot both take the last place."""
    reasons = check(draft)
    if reasons:
        raise ArtifactRefused(reasons)
    async with conn.transaction():
        if draft.run_id is not None:
            status = await conn.fetchval("SELECT status FROM runs WHERE id = $1 FOR UPDATE", draft.run_id)
            if status is None:
                raise ArtifactRefused([f"the run {draft.run_id} does not exist"])
            if status != "running":
                raise ArtifactRefused([f"the run {draft.run_id} is {status}; only a running run saves artifacts"])
            written = await conn.fetchval("SELECT count(*) FROM artifacts WHERE run_id = $1", draft.run_id)
            if (written or 0) >= max_per_run:
                raise ArtifactRefused([f"the run {draft.run_id} has saved its ceiling of {max_per_run} artifacts"])
        drawings = (
            None
            if draft.chart_drawings is None
            else json.dumps({"symbol": draft.chart_drawings.symbol, "ids": draft.chart_drawings.ids})
        )
        artifact_id = await conn.fetchval(
            """
            INSERT INTO artifacts (title, kind, collection, summary, source_url, symbol, chart_drawings, author, run_id,
                                   size_bytes)
            VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9, $10)
            RETURNING id
            """,
            draft.title.strip(),
            draft.kind,
            draft.collection,
            draft.summary,
            draft.source_url,
            draft.symbol,
            drawings,
            author,
            draft.run_id,
            len(draft.body.encode("utf-8")),
        )
        await conn.execute("INSERT INTO artifact_bodies (artifact_id, body) VALUES ($1, $2)", artifact_id, draft.body)
        return int(artifact_id)  # pyright: ignore[reportArgumentType]  # RETURNING id of an insert is never null


_DESCRIPTION = """
    a.id, a.title, a.kind, a.collection, a.summary, a.source_url, a.symbol, a.chart_drawings, a.author, a.run_id,
    a.size_bytes, a.created_at, r.automation_name
    FROM artifacts a LEFT JOIN runs r ON r.id = a.run_id
"""


@dataclass(frozen=True)
class Description:
    id: int
    title: str
    kind: str
    collection: str
    summary: str
    source_url: str | None
    symbol: str | None
    chart_drawings: ChartDrawings | None
    author: str
    run_id: int | None
    automation: str | None
    size_bytes: int
    created_at: datetime


def _description(row: asyncpg.Record) -> Description:
    raw = row["chart_drawings"]
    drawings = None
    if raw is not None:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
        drawings = ChartDrawings(symbol=parsed["symbol"], ids=list(parsed["ids"]))
    return Description(
        id=row["id"],
        title=row["title"],
        kind=row["kind"],
        collection=row["collection"],
        summary=row["summary"],
        source_url=row["source_url"],
        symbol=row["symbol"],
        chart_drawings=drawings,
        author=row["author"],
        run_id=row["run_id"],
        automation=row["automation_name"],
        size_bytes=row["size_bytes"],
        created_at=row["created_at"],
    )


Direction = Literal["newest", "oldest"]
MAX_QUERY = 200


def like_pattern(text: str) -> str:
    """`text` as a substring pattern for ILIKE ... ESCAPE '\\': the operator's `%` or `_` is a character, not a wildcard."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


MAX_WORDS = 8


def search_words(q: str | None) -> list[str]:
    """The words of a search, at most `MAX_WORDS`, each found on its own: "PSV 8 grudnia" finds "PSV US100 — 8 grudnia"."""
    return (q or "").split()[:MAX_WORDS]


def listing_query(
    *,
    q: str | None = None,
    collection: str | None = None,
    automation: str | None = None,
    direction: Direction = "newest",
    cursor: int | None = None,
    limit: int = 50,
) -> tuple[str, list[object]]:
    """The statement and its arguments. `cursor` is the last id of the page already read, in either direction. The
    search reads the title and the summary, never the body, which lives in another table."""
    conditions: list[str] = []
    args: list[object] = []

    def arg(value: object) -> str:
        args.append(value)
        return f"${len(args)}"

    if collection is not None:
        conditions.append(f"a.collection = {arg(collection)}")
    if automation is not None:
        conditions.append(f"r.automation_name = {arg(automation)}")
    # Every word, anywhere in either: one ILIKE per word over the two joined, which measured three times faster than one
    # per column at 50,000.
    for word in search_words(q):
        conditions.append(f"(a.title || ' ' || a.summary) ILIKE {arg(like_pattern(word))} ESCAPE '\\'")
    if cursor is not None:
        conditions.append(f"a.id {'<' if direction == 'newest' else '>'} {arg(cursor)}")
    where = f"WHERE {' AND '.join(conditions)} " if conditions else ""
    order = "DESC" if direction == "newest" else "ASC"
    page = max(1, min(limit, MAX_PAGE))
    return f"SELECT {_DESCRIPTION} {where}ORDER BY a.id {order} LIMIT {arg(page)}", args


async def listing(
    conn: asyncpg.Connection,
    *,
    q: str | None = None,
    collection: str | None = None,
    automation: str | None = None,
    direction: Direction = "newest",
    cursor: int | None = None,
    limit: int = 50,
) -> list[Description]:
    """A page at a time, newest or oldest first. On demand only, never on a timer: a rare collection walks the primary
    key back (9 ms at 50,000 artifacts, measured 8.12.2026), and a search with no hit reads every description (about
    210 ms at 50,000, the same day): no index until a measurement says otherwise."""
    sql, args = listing_query(
        q=q, collection=collection, automation=automation, direction=direction, cursor=cursor, limit=limit
    )
    return [_description(row) for row in await conn.fetch(sql, *args)]


async def collections(conn: asyncpg.Connection) -> list[asyncpg.Record]:
    """Each collection with how many artifacts it holds and when the newest was saved — the screen's filter."""
    return await conn.fetch(
        "SELECT collection, count(*) AS artifacts, max(created_at) AS latest FROM artifacts GROUP BY collection "
        "ORDER BY collection"
    )


async def read(conn: asyncpg.Connection, artifact_id: int) -> tuple[Description, str]:
    row = await conn.fetchrow(
        f"SELECT {_DESCRIPTION} WHERE a.id = $1",
        artifact_id,
    )
    if row is None:
        raise ArtifactNotFound(str(artifact_id))
    body = await conn.fetchval("SELECT body FROM artifact_bodies WHERE artifact_id = $1", artifact_id)
    if body is None:
        raise ArtifactNotFound(str(artifact_id))
    return _description(row), str(body)


async def delete(conn: asyncpg.Connection, artifact_id: int) -> None:
    deleted = await conn.fetchval("DELETE FROM artifacts WHERE id = $1 RETURNING id", artifact_id)
    if deleted is None:
        raise ArtifactNotFound(str(artifact_id))
