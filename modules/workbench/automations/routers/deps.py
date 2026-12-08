"""What a route reaches for, and the two refusals every route here may answer with."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ..contract import RefusalOut
from ..roles import Role, request_admits

BIGINT = 2**63 - 1
INTEGER = 2**31 - 1

REFUSALS: dict[int | str, dict] = {
    403: {
        "model": RefusalOut,
        "description": "the caller lacks the role this needs: writer, or operator-action to delete, run or cancel",
    },
    404: {"description": "nothing by that name or id"},
    422: {"model": RefusalOut, "description": "every reason the request was refused"},
}


def pool(request: Request):
    return request.app.state.pool


def clock(state) -> datetime:
    """The time a request or a tool acts at; a test sets `state.now`."""
    now = getattr(state, "now", None)
    return now() if now is not None else datetime.now(UTC)


def require_writer(request: Request) -> None:
    """The terminal writes; the iPhone app reads the same contract and is refused here."""
    if not request_admits(request, Role.WRITER):
        raise HTTPException(status_code=403, detail="this caller may read, not write, the automations package")


def require_operator_action(request: Request) -> None:
    """Delete an artifact, run, cancel: a writer, or a screen of the operator's that may do only these three."""
    if not (request_admits(request, Role.WRITER) or request_admits(request, Role.OPERATOR_ACTION)):
        raise HTTPException(status_code=403, detail="this caller may not delete, run or cancel in the automations package")


def refused(detail: str, reasons: list[str], status: int = 422) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail, "reasons": reasons})


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"{what} does not exist")
