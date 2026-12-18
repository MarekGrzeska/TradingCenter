"""`/drawings` — the objects standing on an instrument's chart, and the operator's hand on them: read, correct, remove,
and no POST, because drawing with the mouse is a different change. Nothing here has a cursor: a drawing is state."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from .. import store
from ..auth import current_principal
from ..contract import ChartDrawingOut, PatchDrawingIn
from ..models import ChartDrawing, ChartLevel, ChartSpan, ChartTrendline, ChartZone

router = APIRouter()


@router.get("/drawings")
async def list_drawings(
    request: Request,
    symbol: str = Query(description="the instrument whose drawings to read, e.g. US100"),
    _: str = Depends(current_principal),
) -> list[ChartDrawingOut]:
    async with request.app.state.agent.pool.acquire() as conn:
        drawings = await store.list_drawings(conn, symbol=symbol)
    return [ChartDrawingOut.from_drawing(drawing) for drawing in drawings]


_Columns = tuple[float | None, float | None, datetime | None, datetime | None]


def _resolve_geometry(drawing: ChartDrawing, patch: PatchDrawingIn) -> _Columns:
    """The patch's human-named prices and moments, turned into the columns storage keeps — and refused when they
    name a role this shape does not have. Checked against the drawing as it stands, not the patch alone."""
    geometry = drawing.geometry

    def reject(*fields: str) -> None:
        named = [field for field in fields if getattr(patch, field) is not None]
        if named:
            raise HTTPException(
                422,
                f"{', '.join(named)} is not something a {geometry.kind} has; "
                f"correct a {geometry.kind} with "
                + {
                    "level": "`price`",
                    "zone": "`top` and `bottom`",
                    "trendline": "`a_price` and `b_price`",
                    "span": "`start` and `end`",
                }[geometry.kind],
            )

    if isinstance(geometry, ChartSpan):
        reject("price", "top", "bottom", "a_price", "b_price")
        if patch.end is not None and geometry.end is None:
            raise HTTPException(
                422, "this span is a single moment and has no end to move; ask the agent to redraw it as a stretch"
            )
        start = patch.start if patch.start is not None else geometry.start
        end = patch.end if patch.end is not None else geometry.end
        if end is not None and end <= start:
            raise HTTPException(
                422,
                f"a span's end ({end.isoformat()}) must stay after its start ({start.isoformat()}); "
                "send both if you mean to move it past itself.",
            )
        return None, None, patch.start, patch.end

    reject("start", "end")
    if isinstance(geometry, ChartLevel):
        reject("top", "bottom", "a_price", "b_price")
        return patch.price, None, None, None

    if isinstance(geometry, ChartZone):
        reject("price", "a_price", "b_price")
        bottom = patch.bottom if patch.bottom is not None else geometry.bottom
        top = patch.top if patch.top is not None else geometry.top
        if top <= bottom:
            raise HTTPException(
                422,
                f"a zone's top ({top:g}) must stay above its bottom ({bottom:g}); "
                "send both if you mean to move the band past itself.",
            )
        return patch.bottom, patch.top, None, None

    assert isinstance(geometry, ChartTrendline)
    reject("price", "top", "bottom")
    return patch.a_price, patch.b_price, None, None


@router.patch("/drawings/{drawing_id}")
async def patch_drawing(
    request: Request,
    drawing_id: int,
    patch: PatchDrawingIn,
    _: str = Depends(current_principal),
) -> ChartDrawingOut:
    """The correction keeps the drawing's identity: same id, same kind, same instrument,
    so a model that read the id before the operator moved the level still points at the
    same object (specs/agent-chart-drawings, "Operator cofa rysunek ręką")."""
    async with request.app.state.agent.pool.acquire() as conn, conn.transaction():
        standing = await store.lock_drawing(conn, drawing_id=drawing_id)
        if standing is None:
            raise HTTPException(404, f"no drawing #{drawing_id}")
        price_a, price_b, time_a, time_b = _resolve_geometry(standing, patch)
        corrected = await store.update_drawing(
            conn,
            drawing_id=drawing_id,
            price_a=price_a,
            price_b=price_b,
            label=patch.label,
            hidden=patch.hidden,
            time_a=time_a,
            time_b=time_b,
            set_note=patch.note is not None,
            note=(patch.note or "").strip() or None,
            color=patch.color,
        )
    # The row is locked for the whole transaction, so it cannot have gone between the
    # read and the write — this is the type narrowing, not a race being handled.
    assert corrected is not None
    return ChartDrawingOut.from_drawing(corrected)


@router.delete("/drawings/{drawing_id}", status_code=204)
async def delete_drawing(
    request: Request,
    drawing_id: int,
    _: str = Depends(current_principal),
) -> None:
    async with request.app.state.agent.pool.acquire() as conn:
        removed = await store.delete_drawing(conn, drawing_id=drawing_id)
    if not removed:
        # Not a quiet success: an object the operator saw and cannot remove is a fact they need, and a
        # 204 over nothing hides it until the next read brings the drawing back.
        raise HTTPException(404, f"no drawing #{drawing_id}")
