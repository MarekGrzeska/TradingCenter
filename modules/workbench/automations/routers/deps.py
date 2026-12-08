"""What a route reaches for, and the two refusals every route here may answer with."""

from __future__ import annotations

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ..contract import RefusalOut
from ..roles import Role, request_admits

BIGINT = 2**63 - 1
INTEGER = 2**31 - 1

REFUSALS: dict[int | str, dict] = {
    403: {"model": RefusalOut, "description": "the caller is not one of this package's writers"},
    404: {"description": "nothing by that name or id"},
    422: {"model": RefusalOut, "description": "every reason the request was refused"},
}


def pool(request: Request):
    return request.app.state.pool


def require_writer(request: Request) -> None:
    """The terminal writes; the iPhone app reads the same contract and is refused here."""
    if not request_admits(request, Role.WRITER):
        raise HTTPException(status_code=403, detail="this caller may read, not write, the automations package")


def refused(detail: str, reasons: list[str], status: int = 422) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail, "reasons": reasons})


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"{what} does not exist")
