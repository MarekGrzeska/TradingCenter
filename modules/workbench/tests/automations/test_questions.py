"""Questions a run leaves and the operator's answers and hints: the rules as functions, and once each, against the
database, how the next run gets them — once, held by its run, kept only when that run completed."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from automations import automations, questions, roles, runs
from automations.questions import Draft, QuestionRefused

from .builders import principal, running

NOW = datetime(2026, 12, 15, 6, 0, tzinfo=UTC)
ASK = ("mcp__tc-automations__leave_questions", "mcp__tc-automations__read_operator_input")


def _q(text: str = "Który instrument?", options: tuple[str, ...] = ("złoto", "ropa"), default: str = "oba") -> Draft:
    return Draft(text, list(options), default)


# ---------------------------------------------------------------------------------------------------------------- rules


def test_a_question_without_a_default_answer_or_with_one_option_twice_is_refused_at_its_place() -> None:
    assert questions.check_draft(2, _q(default="  ")) == [
        "questions[2].default_answer: say what the run will do if the operator does not answer"
    ]
    assert questions.check_draft(0, _q(options=("US100", "US100 ", "złoto"))) == [
        "questions[0].options[1]: the same as an earlier option"
    ]


def test_the_ceiling_refuses_the_call_that_would_pass_it() -> None:
    assert questions.over_ceiling(4, 1, 5) is None
    assert "ceiling of 5" in (questions.over_ceiling(4, 2, 5) or "")


def test_an_open_question_expires_by_its_age_and_nothing_else() -> None:
    eight_days = NOW - timedelta(days=8)

    assert questions.shown_state("open", eight_days, NOW, 7) == "expired"
    assert questions.shown_state("answered", eight_days, NOW, 7) == "answered"
    assert questions.shown_state("open", NOW - timedelta(days=6), NOW, 7) == "open"


def test_an_answer_may_change_until_a_completed_run_received_it() -> None:
    created = NOW - timedelta(days=1)

    assert questions.may_answer("answered", created, False, 42, NOW, 7) is None
    assert "received by run 42" in (questions.may_answer("answered", created, True, 42, NOW, 7) or "")
    assert (questions.may_answer("open", NOW - timedelta(days=8), False, None, NOW, 7) or "").startswith("expired")
    assert "withdrawn" in (questions.may_answer("withdrawn", created, False, None, NOW, 7) or "")


def test_an_answer_needs_an_option_or_a_text_and_an_option_that_exists() -> None:
    assert questions.check_answer(None, " ", ["a"]) == ["answer: choose an option, write a text, or both"]
    assert questions.check_answer(3, None, ["a", "b"]) == ["option: the question has 2 options, numbered from 0"]
    assert questions.check_answer(1, "i jeszcze to", ["a", "b"]) == []


# ------------------------------------------------------------------------------------------------------------- the run


async def _answered(db, run_id: int) -> int:
    [qid] = await questions.leave(db, run_id, [_q()], ceiling=5)
    await questions.answer(db, qid, option=1, text=None, skip=False, via="ios", now=datetime.now(UTC), valid_days=7)
    return qid


@pytest.mark.db
async def test_a_run_over_the_ceiling_leaves_none_and_an_ended_run_leaves_nothing(db) -> None:
    run_id = await running(db, tools=ASK)
    await questions.leave(db, run_id, [_q()] * 4, ceiling=5)

    with pytest.raises(QuestionRefused, match="ceiling of 5"):
        await questions.leave(db, run_id, [_q()] * 2, ceiling=5)
    await runs.finish(db, run_id, "completed", reason=None, summary=None, result=None, now=datetime.now(UTC))
    with pytest.raises(QuestionRefused, match="only a running run"):
        await questions.leave(db, run_id, [_q()], ceiling=5)

    assert await db.fetchval("SELECT count(*) FROM questions") == 4


@pytest.mark.db
async def test_a_run_whose_profile_lacks_the_tool_is_refused(db) -> None:
    run_id = await running(db, tools=("mcp__tc-automations__save_artifact",))

    with pytest.raises(QuestionRefused, match="was not given mcp__tc-automations__leave_questions"):
        await questions.leave(db, run_id, [_q()], ceiling=5)


@pytest.mark.db
async def test_the_next_run_gets_answers_and_hints_twice_alike_and_once_completed_never_again(db) -> None:
    first = await running(db, tools=ASK)
    qid = await _answered(db, first)
    await questions.add_hint(db, "psv-us100", "tylko złoto", via="terminal")
    await runs.finish(db, first, "completed", reason=None, summary=None, result=None, now=datetime.now(UTC))

    second = await running(db, tools=ASK)
    one = await questions.read_for_run(db, second, now=datetime.now(UTC), valid_days=7)
    two = await questions.read_for_run(db, second, now=datetime.now(UTC), valid_days=7)
    await runs.finish(db, second, "completed", reason=None, summary=None, result=None, now=datetime.now(UTC))
    third = await running(db, tools=ASK)
    after = await questions.read_for_run(db, third, now=datetime.now(UTC), valid_days=7)

    assert [r["id"] for r in one.received] == [r["id"] for r in two.received] == [qid]
    assert [h["text"] for h in one.hints] == [h["text"] for h in two.hints] == ["tylko złoto"]
    assert (after.received, after.hints) == ([], [])
    with pytest.raises(QuestionRefused, match=f"received by run {second}"):
        await questions.answer(db, qid, option=0, text=None, skip=False, via="ios", now=datetime.now(UTC), valid_days=7)


@pytest.mark.db
async def test_a_run_that_failed_lets_go_and_another_automation_never_gets_them(db) -> None:
    first = await running(db, tools=ASK)
    qid = await _answered(db, first)
    await runs.finish(db, first, "completed", reason=None, summary=None, result=None, now=datetime.now(UTC))

    other = await running(db, "lab-koncepcje", tools=ASK)
    elsewhere = await questions.read_for_run(db, other, now=datetime.now(UTC), valid_days=7)
    await runs.finish(db, other, "completed", reason=None, summary=None, result=None, now=datetime.now(UTC))
    timed_out = await running(db, tools=ASK)
    taken = await questions.read_for_run(db, timed_out, now=datetime.now(UTC), valid_days=7)
    await runs.finish(db, timed_out, "failed", reason="timeout", summary=None, result=None, now=datetime.now(UTC))
    next_one = await running(db, tools=ASK)
    again = await questions.read_for_run(db, next_one, now=datetime.now(UTC), valid_days=7)

    assert elsewhere.received == []
    assert [r["id"] for r in taken.received] == [r["id"] for r in again.received] == [qid]


@pytest.mark.db
async def test_a_question_past_its_days_is_delivered_once_as_expired_and_refuses_an_answer(db) -> None:
    first = await running(db, tools=ASK)
    [qid] = await questions.leave(db, first, [_q()], ceiling=5)
    await db.execute("UPDATE questions SET created_at = now() - interval '8 days'")
    await runs.finish(db, first, "completed", reason=None, summary=None, result=None, now=datetime.now(UTC))

    second = await running(db, tools=ASK)
    got = await questions.read_for_run(db, second, now=datetime.now(UTC), valid_days=7)

    assert [(r["id"], r["default_answer"]) for r in got.received] == [(qid, "oba")]
    assert got.still_open == []
    with pytest.raises(QuestionRefused, match="expired"):
        await questions.answer(db, qid, option=0, text=None, skip=False, via="ios", now=datetime.now(UTC), valid_days=7)


@pytest.mark.db
async def test_deleting_the_automation_withdraws_every_undelivered_question_answered_or_not(db) -> None:
    run_id = await running(db, tools=ASK)
    [first, _] = await questions.leave(db, run_id, [_q(), _q()], ceiling=5)
    await questions.answer(db, first, option=0, text=None, skip=False, via="ios", now=datetime.now(UTC), valid_days=7)
    await runs.finish(db, run_id, "completed", reason=None, summary=None, result=None, now=datetime.now(UTC))

    await automations.delete(db, "psv-us100")

    rows = await questions.listing(db, automation="psv-us100", now=datetime.now(UTC), valid_days=7)
    assert [r["state"] for r in rows] == ["withdrawn", "withdrawn"]


@pytest.mark.db
async def test_the_list_counts_open_questions_only(db) -> None:
    run_id = await running(db, tools=ASK)
    ids = await questions.leave(db, run_id, [_q()] * 4, ceiling=5)
    await questions.answer(db, ids[0], option=0, text=None, skip=False, via="ios", now=datetime.now(UTC), valid_days=7)

    assert await questions.open_counts(db, now=datetime.now(UTC), valid_days=7) == {"psv-us100": 3}


# --------------------------------------------------------------------------------------------------------------- roles


@pytest.mark.db
async def test_the_runner_asks_but_never_answers_its_own_question(app, pool, settings, monkeypatch) -> None:
    app.state.pool, app.state.settings = pool, settings
    async with pool.acquire() as conn:
        run_id = await running(conn, tools=ASK)
    monkeypatch.setattr(roles, "request_header", lambda name: principal("agent"))

    _, left = await app.state.mcp_server.call_tool(
        "leave_questions",
        {"run_id": run_id, "questions": [{"text": "Złoto?", "options": ["tak", "nie"], "default_answer": "tak"}]},
    )
    qid = left["questions"][0]["id"]
    with pytest.raises(ToolError, match="writer role"):
        await app.state.mcp_server.call_tool("answer_question", {"question_id": qid, "option": 1})

    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT state FROM questions WHERE id = $1", qid) == "open"


@pytest.mark.db
async def test_the_iphone_app_answers_over_rest_and_the_list_counts_one_fewer(app, pool, settings) -> None:
    from .builders import rest

    async with pool.acquire() as conn:
        run_id = await running(conn, tools=ASK)
        [qid, _] = await questions.leave(conn, run_id, [_q(), _q()], ceiling=5)

    async with rest(app, pool, settings, "ios") as client:
        answered = await client.post(f"/questions/{qid}/answer", json={"option": 1})
        listed = await client.get("/automations")
        one = await client.get("/automations/psv-us100")

    assert (answered.status_code, answered.json()["state"], answered.json()["answered_via"]) == (200, "answered", "ios")
    assert listed.json()["automations"][0]["open_questions"] == one.json()["open_questions"] == 1
