"""Questions a run leaves the operator, the operator's answers and hints, and how the next run gets them
(`automations-questions`).

    open → answered | skipped → (taken by a run) → delivered once that run completed
    open → expired (by age, never stored) → delivered once, as expired
    open → withdrawn (the automation was deleted)

Nobody waits: every question carries what the run will do without an answer. A read marks what it returned as taken by
its run; the run's end decides whether that sticks — completed delivers it, any other end lets it go to the next run.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

import asyncpg

Via = Literal["terminal", "ios", "tools"]
Shown = Literal["open", "answered", "skipped", "expired", "withdrawn"]

MAX_TEXT = 1000
MAX_OPTIONS = 6
MAX_OPTION = 200
MAX_DEFAULT = 500
MAX_ANSWER = 2000
MAX_HINT = 2000
MAX_HINTS = 20
MAX_PAGE = 100

LEAVE_TOOL = "mcp__tc-automations__leave_questions"
READ_TOOL = "mcp__tc-automations__read_operator_input"


class QuestionRefused(ValueError):
    def __init__(self, reasons: list[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


class QuestionNotFound(LookupError):
    pass


# ---------------------------------------------------------------------------------------------------------------- rules


@dataclass(frozen=True)
class Draft:
    text: str
    options: list[str]
    default_answer: str


def check_draft(index: int, draft: Draft) -> list[str]:
    """Every reason one question cannot be left, each naming it by its place in the call."""
    at = f"questions[{index}]"
    reasons: list[str] = []
    if not 1 <= len(draft.text.strip()) <= MAX_TEXT:
        reasons.append(f"{at}.text: 1 to {MAX_TEXT} characters")
    if len(draft.options) > MAX_OPTIONS:
        reasons.append(f"{at}.options: at most {MAX_OPTIONS}")
    for i, option in enumerate(draft.options):
        if not 1 <= len(option.strip()) <= MAX_OPTION:
            reasons.append(f"{at}.options[{i}]: 1 to {MAX_OPTION} characters")
        elif option.strip() in (o.strip() for o in draft.options[:i]):
            reasons.append(f"{at}.options[{i}]: the same as an earlier option")
    if not draft.default_answer.strip():
        reasons.append(f"{at}.default_answer: say what the run will do if the operator does not answer")
    elif len(draft.default_answer) > MAX_DEFAULT:
        reasons.append(f"{at}.default_answer: at most {MAX_DEFAULT} characters")
    return reasons


def over_ceiling(already: int, adding: int, ceiling: int) -> str | None:
    if already + adding <= ceiling:
        return None
    return (
        f"the ceiling of {ceiling} questions per run: this run has left {already}, and {adding} more would pass it; "
        "nothing was saved"
    )


def expired(created_at: datetime, now: datetime, valid_days: int) -> bool:
    return now - created_at >= timedelta(days=valid_days)


def shown_state(state: str, created_at: datetime, now: datetime, valid_days: int) -> Shown:
    """What a screen and a run see: an open question past its validity is expired, though nothing stored says so."""
    if state == "open" and expired(created_at, now, valid_days):
        return "expired"
    return state  # pyright: ignore[reportReturnType]


def may_answer(
    state: str, created_at: datetime, delivered: bool, taken_by_run: int | None, now: datetime, valid_days: int
) -> str | None:
    """Why the operator may not answer, skip or change this question now; None when they may."""
    shown = shown_state(state, created_at, now, valid_days)
    if shown == "withdrawn":
        return "the question was withdrawn with its automation"
    if delivered:
        return f"the answer was already received by run {taken_by_run}; it can no longer change"
    if shown == "expired":
        return f"expired: the question is older than {valid_days} days; the run takes its default answer"
    return None


def check_answer(option: int | None, text: str | None, options: list[str]) -> list[str]:
    reasons: list[str] = []
    if option is None and not (text or "").strip():
        reasons.append("answer: choose an option, write a text, or both")
    if option is not None and not 0 <= option < len(options):
        reasons.append(f"option: the question has {len(options)} options, numbered from 0")
    if text is not None and len(text) > MAX_ANSWER:
        reasons.append(f"text: at most {MAX_ANSWER} characters")
    return reasons


def check_hint(text: str, pending: int) -> list[str]:
    reasons: list[str] = []
    if not 1 <= len(text.strip()) <= MAX_HINT:
        reasons.append(f"text: 1 to {MAX_HINT} characters")
    if pending >= MAX_HINTS:
        reasons.append(f"the automation already has {MAX_HINTS} hints no run has received; delete one first")
    return reasons


# -------------------------------------------------------------------------------------------------------------- the run


@dataclass(frozen=True)
class RunGrant:
    automation_id: int | None
    automation: str


async def granted(conn: asyncpg.Connection, run_id: int, tool: str) -> RunGrant:
    """The run, when it is running and its profile names `tool`; refused otherwise. The row is locked for the length of
    the caller's transaction, so the run cannot end halfway through a write made in its name."""
    row = await conn.fetchrow(
        "SELECT automation_id, automation_name, status, tools FROM runs WHERE id = $1 FOR SHARE", run_id
    )
    if row is None:
        raise QuestionRefused([f"run_id: there is no run {run_id}"])
    if row["status"] != "running":
        raise QuestionRefused([f"run_id: the run {run_id} is {row['status']}; only a running run may do this"])
    if tool not in (row["tools"] or []):
        raise QuestionRefused([f"the run {run_id}'s automation was not given {tool}"])
    return RunGrant(automation_id=row["automation_id"], automation=row["automation_name"])


async def leave(conn: asyncpg.Connection, run_id: int, drafts: list[Draft], *, ceiling: int) -> list[int]:
    """All of them or none, under the run's ceiling."""
    reasons = [reason for i, draft in enumerate(drafts) for reason in check_draft(i, draft)]
    if not drafts:
        reasons.append("questions: at least one")
    if reasons:
        raise QuestionRefused(reasons)
    async with conn.transaction():
        grant = await granted(conn, run_id, LEAVE_TOOL)
        # FOR SHARE in `granted` lets two calls of one run count the same `already`; this makes them take turns.
        await conn.execute("SELECT 1 FROM runs WHERE id = $1 FOR UPDATE", run_id)
        already = await conn.fetchval("SELECT count(*) FROM questions WHERE run_id = $1", run_id)
        if (problem := over_ceiling(int(already or 0), len(drafts), ceiling)) is not None:
            raise QuestionRefused([problem])
        ids = []
        for draft in drafts:
            ids.append(
                await conn.fetchval(
                    """
                    INSERT INTO questions (automation_id, automation_name, run_id, text, options, default_answer)
                    VALUES ($1, $2, $3, $4, $5, $6) RETURNING id
                    """,
                    grant.automation_id,
                    grant.automation,
                    run_id,
                    draft.text.strip(),
                    [o.strip() for o in draft.options],
                    draft.default_answer.strip(),
                )
            )
    return ids


@dataclass(frozen=True)
class Input:
    """What a run reads: what it takes (`received`, `hints`), and what is still open, only to know."""

    received: list[asyncpg.Record]
    hints: list[asyncpg.Record]
    still_open: list[asyncpg.Record]


async def read_for_run(conn: asyncpg.Connection, run_id: int, *, now: datetime, valid_days: int) -> Input:
    """Answers, skips and expired questions, and hints, not yet delivered and not held by another running run — each
    marked as this run's. A second read in the same run returns the same."""
    cutoff = now - timedelta(days=valid_days)
    async with conn.transaction():
        grant = await granted(conn, run_id, READ_TOOL)
        # Free: nobody holds it, this run holds it, or the run that held it is no longer running (its end let it go).
        free = """
            (q.taken_by_run IS NULL OR q.taken_by_run = $2
             OR NOT EXISTS (SELECT 1 FROM runs h WHERE h.id = q.taken_by_run AND h.status = 'running'))
        """
        received = await conn.fetch(
            f"""
            UPDATE questions q SET taken_by_run = $2
            WHERE q.automation_name = $1 AND NOT q.delivered AND {free}
              AND (q.state IN ('answered', 'skipped') OR (q.state = 'open' AND q.created_at <= $3))
            RETURNING q.*
            """,
            grant.automation,
            run_id,
            cutoff,
        )
        hints = await conn.fetch(
            f"""
            UPDATE hints q SET taken_by_run = $2
            FROM automations a
            WHERE a.name = $1 AND q.automation_id = a.id AND NOT q.delivered AND {free}
            RETURNING q.*, a.name AS automation_name
            """,
            grant.automation,
            run_id,
        )
        # `NOT delivered` changes no answer (an open question is never delivered) but lets `questions_pending` serve it.
        still_open = await conn.fetch(
            "SELECT * FROM questions WHERE automation_name = $1 AND NOT delivered AND state = 'open' AND created_at > $2"
            " ORDER BY id",
            grant.automation,
            cutoff,
        )
    return Input(
        received=sorted(received, key=lambda r: r["id"]), hints=sorted(hints, key=lambda r: r["id"]), still_open=still_open
    )


async def settle(conn: asyncpg.Connection, run_id: int, completed: bool) -> None:
    """At a run's end: what it took is delivered when it completed, and let go for the next run otherwise."""
    for table in ("questions", "hints"):
        if completed:
            await conn.execute(f"UPDATE {table} SET delivered = true WHERE taken_by_run = $1 AND NOT delivered", run_id)
        else:
            await conn.execute(f"UPDATE {table} SET taken_by_run = NULL WHERE taken_by_run = $1 AND NOT delivered", run_id)


# --------------------------------------------------------------------------------------------------------- the operator


async def answer(
    conn: asyncpg.Connection,
    question_id: int,
    *,
    option: int | None,
    text: str | None,
    skip: bool,
    via: Via,
    now: datetime,
    valid_days: int,
) -> asyncpg.Record:
    """Answered or skipped — again, too, until a completed run received it. A change lets go of a run's hold, so the
    answer the next run gets is the one standing now."""
    async with conn.transaction():
        row = await conn.fetchrow("SELECT * FROM questions WHERE id = $1 FOR UPDATE", question_id)
        if row is None:
            raise QuestionNotFound(str(question_id))
        refusal = may_answer(row["state"], row["created_at"], row["delivered"], row["taken_by_run"], now, valid_days)
        if refusal is not None:
            raise QuestionRefused([refusal])
        if not skip and (reasons := check_answer(option, text, list(row["options"]))):
            raise QuestionRefused(reasons)
        updated = await conn.fetchrow(
            """
            UPDATE questions SET state = $2, answer_option = $3, answer_text = $4, answered_at = $5, answered_via = $6,
                   taken_by_run = NULL
            WHERE id = $1 RETURNING *
            """,
            question_id,
            "skipped" if skip else "answered",
            None if skip else option,
            None if skip or not (text or "").strip() else text.strip(),  # pyright: ignore[reportOptionalMemberAccess]
            now,
            via,
        )
    assert updated is not None
    return updated


async def add_hint(conn: asyncpg.Connection, automation: str, text: str, *, via: Via) -> asyncpg.Record:
    async with conn.transaction():
        # FOR UPDATE, not SHARE: two hints at once would both count the same pending ones and pass the ceiling.
        automation_id = await conn.fetchval("SELECT id FROM automations WHERE name = $1 FOR UPDATE", automation)
        if automation_id is None:
            raise QuestionRefused([f"automation: there is no automation {automation}"])
        pending = await conn.fetchval(
            "SELECT count(*) FROM hints WHERE automation_id = $1 AND NOT delivered", automation_id
        )
        if reasons := check_hint(text, int(pending or 0)):
            raise QuestionRefused(reasons)
        row = await conn.fetchrow(
            "INSERT INTO hints (automation_id, text, given_via) VALUES ($1, $2, $3) RETURNING *",
            automation_id,
            text.strip(),
            via,
        )
    assert row is not None
    return row


async def delete_hint(conn: asyncpg.Connection, hint_id: int) -> None:
    async with conn.transaction():
        row = await conn.fetchrow("SELECT delivered, taken_by_run FROM hints WHERE id = $1 FOR UPDATE", hint_id)
        if row is None:
            raise QuestionNotFound(str(hint_id))
        if row["delivered"]:
            raise QuestionRefused([f"the hint was already received by run {row['taken_by_run']}; it stays"])
        await conn.execute("DELETE FROM hints WHERE id = $1", hint_id)


async def withdraw(conn: asyncpg.Connection, automation: str) -> None:
    """With the automation: nothing of it waits for a run any more, so a later automation of the same name inherits no
    answer."""
    await conn.execute(
        "UPDATE questions SET state = 'withdrawn', taken_by_run = NULL WHERE automation_name = $1 AND NOT delivered "
        "AND state <> 'withdrawn'",
        automation,
    )


# -------------------------------------------------------------------------------------------------------------- reading


async def listing(
    conn: asyncpg.Connection,
    *,
    automation: str | None = None,
    run_id: int | None = None,
    state: Shown | None = None,
    now: datetime,
    valid_days: int,
    before: int | None = None,
    limit: int = 50,
) -> list[asyncpg.Record]:
    """Newest first, a page at a time; `state` is the shown state, so `open` excludes the expired."""
    cutoff = now - timedelta(days=valid_days)
    where, args = ["id < $1"], [before if before is not None else 2**63 - 1]

    def add(clause: str, value) -> None:
        args.append(value)
        where.append(clause.replace("?", f"${len(args)}"))

    if automation is not None:
        add("automation_name = ?", automation)
    if run_id is not None:
        add("run_id = ?", run_id)
    if state == "open":
        add("state = 'open' AND created_at > ?", cutoff)
    elif state == "expired":
        add("state = 'open' AND created_at <= ?", cutoff)
    elif state is not None:
        add("state = ?", state)
    args.append(max(1, min(limit, MAX_PAGE)))
    return await conn.fetch(
        f"SELECT * FROM questions WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT ${len(args)}", *args
    )


async def pending_hints(conn: asyncpg.Connection, automation: str | None = None) -> list[asyncpg.Record]:
    """Hints no completed run has received, with their automation's name."""
    return await conn.fetch(
        """
        SELECT h.*, a.name AS automation_name FROM hints h JOIN automations a ON a.id = h.automation_id
        WHERE NOT h.delivered AND ($1::text IS NULL OR a.name = $1) ORDER BY h.id
        """,
        automation,
    )


async def open_counts(
    conn: asyncpg.Connection, *, now: datetime, valid_days: int, automation: str | None = None
) -> dict[str, int]:
    """Open questions by automation, or of one: a scan of the pending ones only (`questions_pending`)."""
    rows = await conn.fetch(
        """
        SELECT automation_name, count(*) AS n FROM questions
        WHERE NOT delivered AND state <> 'withdrawn' AND state = 'open' AND created_at > $1
          AND ($2::text IS NULL OR automation_name = $2)
        GROUP BY automation_name
        """,
        now - timedelta(days=valid_days),
        automation,
    )
    return {row["automation_name"]: row["n"] for row in rows}
