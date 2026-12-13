"""Questions and hints over REST: the panel beside an automation and beside a run's artifact, in the terminal and the
iPhone app. Answering, skipping and hints are the operator's actions, which the iPhone app may take without a writer's
role: an answer changes nothing but what the next run reads."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from .. import questions
from ..contract import (
    AnswerIn,
    HintIn,
    HintOut,
    HintsOut,
    QuestionOut,
    QuestionsOut,
    hint,
    question,
    question_page,
)
from ..roles import Role, request_admits
from .deps import BIGINT, REFUSALS, clock, not_found, pool, refused, require_operator_action

router = APIRouter(tags=["questions"])

QUESTION_ID = Path(ge=1, le=BIGINT)
CHANGES = {**REFUSALS, 409: REFUSALS[422]}


def _via(request: Request) -> questions.Via:
    """The terminal writes; a screen that may only act is the iPhone app."""
    return "terminal" if request_admits(request, Role.WRITER) else "ios"


def _days(request: Request) -> int:
    return request.app.state.settings.question_valid_days


@router.get("/questions", response_model=QuestionsOut)
async def list_questions(
    request: Request,
    automation: str | None = Query(default=None, max_length=64),
    run_id: int | None = Query(default=None, ge=1, le=BIGINT),
    state: questions.Shown | None = Query(default=None),
    before: int | None = Query(default=None, ge=1, le=BIGINT),
    limit: int = Query(default=50, ge=1, le=questions.MAX_PAGE),
) -> QuestionsOut:
    """Newest first; narrowed by automation, the run that left them, or the state a screen shows."""
    now = clock(request.app.state)
    async with pool(request).acquire() as conn:
        rows = await questions.listing(
            conn, automation=automation, run_id=run_id, state=state, now=now, valid_days=_days(request), before=before,
            limit=limit,
        )
    return question_page(rows, limit, valid_days=_days(request), now=now)


async def _settle(request: Request, question_id: int, body: AnswerIn | None):
    now = clock(request.app.state)
    async with pool(request).acquire() as conn:
        try:
            row = await questions.answer(
                conn, question_id, option=None if body is None else body.option, text=None if body is None else body.text,
                skip=body is None, via=_via(request), now=now, valid_days=_days(request),
            )
        except questions.QuestionNotFound:
            raise not_found(f"the question {question_id}") from None
        except questions.QuestionRefused as err:
            return refused(f"the question {question_id} was not answered", err.reasons, status=409)
    return question(row, valid_days=_days(request), now=now)


@router.post(
    "/questions/{question_id}/answer",
    response_model=QuestionOut,
    responses=CHANGES,
    dependencies=[Depends(require_operator_action)],
)
async def answer_question(request: Request, body: AnswerIn, question_id: int = QUESTION_ID):
    """An option, a text or both; again, too, until a completed run received it (409 then, with the run)."""
    return await _settle(request, question_id, body)


@router.post(
    "/questions/{question_id}/skip",
    response_model=QuestionOut,
    responses=CHANGES,
    dependencies=[Depends(require_operator_action)],
)
async def skip_question(request: Request, question_id: int = QUESTION_ID):
    """The next run takes the default answer."""
    return await _settle(request, question_id, None)


@router.get("/hints", response_model=HintsOut)
async def list_hints(request: Request, automation: str | None = Query(default=None, max_length=64)) -> HintsOut:
    """The hints no completed run has received yet."""
    async with pool(request).acquire() as conn:
        return HintsOut(hints=[hint(row) for row in await questions.pending_hints(conn, automation)])


@router.post(
    "/automations/{name}/hints",
    response_model=HintOut,
    status_code=201,
    responses=REFUSALS,
    dependencies=[Depends(require_operator_action)],
)
async def save_hint(request: Request, body: HintIn, name: str = Path(min_length=1, max_length=64)):
    """A direction for the automation's next run, with no question behind it."""
    async with pool(request).acquire() as conn:
        try:
            row = await questions.add_hint(conn, name, body.text, via=_via(request))
        except questions.QuestionRefused as err:
            return refused("the hint was not saved", err.reasons)
    return hint({**dict(row), "automation_name": name})


@router.delete(
    "/hints/{hint_id}", status_code=204, responses=CHANGES, dependencies=[Depends(require_operator_action)]
)
async def delete_hint(request: Request, hint_id: int = QUESTION_ID):
    async with pool(request).acquire() as conn:
        try:
            await questions.delete_hint(conn, hint_id)
        except questions.QuestionNotFound:
            raise not_found(f"the hint {hint_id}") from None
        except questions.QuestionRefused as err:
            return refused(f"the hint {hint_id} was not deleted", err.reasons, status=409)
    return Response(status_code=204)
