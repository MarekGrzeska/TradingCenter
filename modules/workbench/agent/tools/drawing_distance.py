"""How far the price is from one drawing (`agent-chart-drawings`, "Rysunek daje regule alertu odległość ceny"): the number
an alert rule compares, read from this module's own table and the archive's current price. Never a conversation tool —
the assembly offers it to the alerts' catalogue alone (`workbench/chart_tools.py`)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

import asyncpg
from pydantic import BaseModel, Field

from .. import store
from ..models import ChartDrawingGeometry, ChartLevel, ChartSpan, ChartTrendline, ChartZone
from .client import ToolOutcome, ToolOutcomeKind

NAME = "drawing_distance"
DESCRIPTION = (
    "How far an instrument's current price is from one object drawn on its chart (a level, a zone or a trend line), "
    "for a notification rule to compare with a threshold. `drawing_id` is the id list_chart_drawings gives; `symbol` "
    "must be the instrument it stands on. distance = price - drawing (0 inside a zone, measured to the nearer edge "
    "outside it); a trend line is extended through its two points to now. above/below/inside are 1 or 0: a rule on "
    "`above` gt 0 fires when the price crosses the drawing upwards. A time span has no price and is refused. Reads only."
)


_SPAN_REFUSAL = "a time span has no price to measure the distance from; point the rule at a level, a zone or a trend line"


class DrawingRefused(Exception):
    """A question with no answer however long one waits: no such drawing, another instrument's, or no price at all."""


class Archive(Protocol):
    async def call(self, name: str, arguments: dict[str, Any]) -> ToolOutcome: ...


class DrawingDistanceOut(BaseModel):
    symbol: str
    drawing_id: int
    kind: Literal["level", "zone", "trendline"]
    label: str | None
    hidden: bool
    price: float | None = Field(description="the current price: the candle being built, or the last closed one when the market is shut")
    price_time: datetime | None
    forming: bool = Field(description="whether `price` is from a candle still being built")
    # A silent archive is an answer with no numbers rather than an error: the rule's look counts it as unavailable,
    # and only a refusal stops a rule from being saved.
    reason: str | None = Field(default=None, description="why there are no numbers this time")
    line: float | None = Field(description="the drawing's price now: a level's price or the trend line's; null for a zone")
    top: float | None = Field(description="a zone's upper edge; null otherwise")
    bottom: float | None = Field(description="a zone's lower edge; null otherwise")
    distance: float | None = Field(description="price minus the drawing; 0 inside a zone")
    abs_distance: float | None
    distance_pct: float | None = Field(description="distance as a percentage of the price")
    above: int | None = Field(description="1 when the price is above the drawing, else 0")
    below: int | None = Field(description="1 when the price is below the drawing, else 0")
    inside: int | None = Field(description="for a zone, 1 inside the band and 0 outside; null for a level or a trend line")


def line_at(geometry: ChartLevel | ChartTrendline, now: datetime) -> float:
    """A level's price, or the straight line through a trend line's two points at `now` — past `b` as well as before `a`."""
    if isinstance(geometry, ChartLevel):
        return geometry.price
    a, b = geometry.a, geometry.b
    slope = (b.price - a.price) / (b.time - a.time).total_seconds()
    return a.price + slope * (now - a.time).total_seconds()


def measure(geometry: ChartDrawingGeometry, price: float, now: datetime) -> dict[str, Any]:
    """The numbers of `DrawingDistanceOut` that depend on the drawing. A drawing's bounds in time change nothing: a zone
    that ended yesterday is still its two prices."""
    if isinstance(geometry, ChartSpan):
        raise DrawingRefused(_SPAN_REFUSAL)
    if isinstance(geometry, ChartZone):
        distance = price - geometry.top if price > geometry.top else price - geometry.bottom if price < geometry.bottom else 0.0
        shape = {"line": None, "top": geometry.top, "bottom": geometry.bottom, "inside": int(distance == 0.0)}
    else:
        line = line_at(geometry, now)
        distance = price - line
        shape = {"line": line, "top": None, "bottom": None, "inside": None}
    return {
        **shape,
        "distance": distance,
        "abs_distance": abs(distance),
        "distance_pct": distance / price * 100 if price else 0.0,
        "above": int(distance > 0),
        "below": int(distance < 0),
    }


class DrawingDistance:
    def __init__(self, pool: asyncpg.Pool, archive: Archive) -> None:
        self._pool = pool
        self._archive = archive

    async def read(self, symbol: str, drawing_id: int, *, now: datetime | None = None) -> DrawingDistanceOut:
        symbol = symbol.strip()
        async with self._pool.acquire() as conn:
            drawing = await store.get_drawing(conn, drawing_id=drawing_id)
        if drawing is None:
            raise DrawingRefused(f"there is no drawing {drawing_id}: it was removed, or the id is not one list_chart_drawings gave")
        if drawing.symbol != symbol:
            raise DrawingRefused(f"drawing {drawing_id} stands on {drawing.symbol}, not on {symbol}")
        if isinstance(drawing.geometry, ChartSpan):
            # Before the price is asked for: a silent archive would otherwise make this read as "no numbers this time".
            raise DrawingRefused(_SPAN_REFUSAL)
        at = now or datetime.now(UTC)
        same = {"symbol": symbol, "drawing_id": drawing_id, "kind": drawing.geometry.kind, "label": drawing.geometry.label, "hidden": drawing.hidden}
        last = await self._last_price(symbol)
        if isinstance(last, str):
            empty = dict.fromkeys(("line", "top", "bottom", "distance", "abs_distance", "distance_pct", "above", "below", "inside"))
            return DrawingDistanceOut(**same, price=None, price_time=None, forming=False, reason=last, **empty)
        return DrawingDistanceOut(
            **same,
            price=last["close"],
            price_time=last["time"],
            forming=bool(last.get("forming")),
            **measure(drawing.geometry, float(last["close"]), at),
        )

    async def _last_price(self, symbol: str) -> dict[str, Any] | str:
        """The archive's answer, or why it gave none this time."""
        outcome = await self._archive.call("get_last_price", {"symbol": symbol})
        if outcome.kind is ToolOutcomeKind.REFUSED:
            raise DrawingRefused(f"the archive refused the price of {symbol}: {outcome.text}")
        if outcome.kind is not ToolOutcomeKind.OK:
            return f"the archive did not answer with the price of {symbol}: {outcome.text}"
        try:
            last = json.loads(outcome.text)
        except json.JSONDecodeError:
            return f"the archive answered the price of {symbol} with something unreadable"
        if last.get("close") is None or last.get("time") is None:
            raise DrawingRefused(f"the archive holds no price for {symbol}: {' '.join(last.get('notes') or [])}".strip())
        return last
