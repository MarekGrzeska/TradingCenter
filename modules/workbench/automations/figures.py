"""A figure of an artifact: candles and the levels and zones drawn over them, as inline SVG. A pure function of its
inputs, so the same candles and the same marks always give the same picture — and a model never carries 60 kB of SVG
through its context. Moved here from the PSV skill's `psv.py svg`; the colours are the terminal's, so a level on the
page wears the colour it wears on the operator's chart."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from html import escape
from typing import Literal

PALETTE = {  # modules/terminal/src/index.css
    "--color-drawing-1": "#009fb4",
    "--color-drawing-2": "#8f5ada",
    "--color-drawing-3": "#7f9422",
    "--color-drawing-4": "#d14f72",
}
UP, DOWN, NAVY, GRID, AXIS = "#17734c", "#b8322a", "#14306b", "#ebe8de", "#85899a"
X0, X1, Y0, Y1 = 58, 690, 16, 524
MONTHS = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
GRID_STEPS = (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000)
CAPTION_LIMIT = 36
# The index CFD's session opens at 23:00 UTC (22:00 in summer): that hour already belongs to the next day.
SESSION_SHIFT = timedelta(hours=2)


@dataclass(frozen=True)
class Candle:
    time: datetime
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class Mark:
    """A level (`price`, from `start` on) or a zone (`bottom`–`top`, between `start` and `end`), as draw_on_chart takes
    them; `label` is the caption printed beside it."""

    kind: Literal["level", "zone"]
    label: str = ""
    color: str | None = None
    price: float | None = None
    top: float | None = None
    bottom: float | None = None
    start: datetime | None = None
    end: datetime | None = None


@dataclass(frozen=True)
class Figure:
    id: str
    symbol: str
    resolution: str
    start: datetime
    end: datetime | None
    aria: str
    marks: tuple[Mark, ...] = ()
    ymin: float | None = None
    ymax: float | None = None


@dataclass(frozen=True)
class Rendered:
    svg: str
    skipped: tuple[str, ...]


def pts(value: float) -> str:
    return f"{round(value):,}".replace(",", " ")


def session_day(moment: datetime) -> str:
    return str((moment + SESSION_SHIFT).date())


def render(figure: Figure, candles: list[Candle]) -> Rendered:
    """The figure as SVG, and the captions of marks left off because they lie outside its price range."""
    if not candles:
        raise ValueError("a figure needs at least one candle")
    lo = figure.ymin if figure.ymin is not None else min(c.low for c in candles)
    hi = figure.ymax if figure.ymax is not None else max(c.high for c in candles)
    pad = (hi - lo) * 0.04 or 1.0
    lo, hi = lo - pad, hi + pad

    def y(price: float) -> float:
        return Y1 - (price - lo) / (hi - lo) * (Y1 - Y0)

    step = (X1 - X0) / len(candles)
    times = [c.time for c in candles]

    def x(index: int) -> float:
        return X0 + step * (index + 0.5)

    def x_at(moment: datetime | None, default: float) -> float:
        if moment is None:
            return default
        return next((x(i) - step / 2 for i, t in enumerate(times) if t >= moment), X1)

    out = [
        f'<svg viewBox="0 0 1000 560" role="img" aria-label="{escape(figure.aria)}">',
        '<g font-family="ui-monospace, Menlo, Consolas, monospace" font-size="11">',
    ]
    grid = next((g for g in GRID_STEPS if (hi - lo) / g <= 14), GRID_STEPS[-1])
    level = (int(lo // grid) + 1) * grid
    while level < hi:
        out.append(f'<line x1="{X0}" x2="{X1}" y1="{y(level):.1f}" y2="{y(level):.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{X0 - 6}" y="{y(level) + 4:.1f}" fill="{AXIS}" text-anchor="end">{pts(level)}</text>')
        level += grid

    daily = figure.resolution in ("DAY", "WEEK")
    last_tick = -99.0
    sessions = [t if daily else t + SESSION_SHIFT for t in times]
    for i, t in enumerate(sessions):
        new = i > 0 and ((t.month != sessions[i - 1].month) if daily else (t.date() != sessions[i - 1].date()))
        if not new or x(i) - last_tick < 42:
            continue
        last_tick = x(i)
        text = MONTHS[t.month - 1] if daily else f"{t.day}.{t.month}"
        out.append(f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{Y0}" y2="{Y1}" stroke="#f1efe7"/>')
        out.append(f'<text x="{x(i):.1f}" y="546" fill="{AXIS}" text-anchor="middle">{text}</text>')

    labels: list[tuple[float, str, str]] = []
    skipped: list[str] = []
    for mark in figure.marks:
        colour = PALETTE.get(mark.color or "", NAVY)
        if mark.kind == "zone" and mark.top is not None and mark.bottom is not None:
            top, bottom = min(mark.top, hi), max(mark.bottom, lo)
            if top <= bottom:
                skipped.append(mark.label or f"{pts(mark.bottom)}–{pts(mark.top)}")
                continue
            left, right = x_at(mark.start, X0), x_at(mark.end, X1)
            out.append(
                f'<rect x="{left:.1f}" y="{y(top):.1f}" width="{right - left:.1f}" '
                f'height="{y(bottom) - y(top):.1f}" fill="{colour}" opacity="0.15"/>'
            )
            labels.append(((y(top) + y(bottom)) / 2, f"{pts(mark.bottom)}–{pts(mark.top)} {mark.label}", colour))
        elif mark.kind == "level" and mark.price is not None:
            if not lo <= mark.price <= hi:
                skipped.append(mark.label or pts(mark.price))
                continue
            out.append(
                f'<line x1="{x_at(mark.start, X0):.1f}" x2="{X1}" y1="{y(mark.price):.1f}" '
                f'y2="{y(mark.price):.1f}" stroke="{colour}" stroke-width="1.5" stroke-dasharray="6 4"/>'
            )
            labels.append((y(mark.price), f"{pts(mark.price)} {mark.label}", colour))

    body = max(1.0, step * 0.62)
    for i, c in enumerate(candles):
        colour = UP if c.close >= c.open else DOWN
        top, bottom = y(max(c.open, c.close)), y(min(c.open, c.close))
        out.append(
            f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{y(c.high):.1f}" y2="{y(c.low):.1f}" '
            f'stroke="{colour}" stroke-width="1"/>'
        )
        out.append(
            f'<rect x="{x(i) - body / 2:.1f}" y="{top:.1f}" width="{body:.1f}" '
            f'height="{max(1.0, bottom - top):.1f}" fill="{colour}"/>'
        )

    last = candles[-1].close
    out.append(
        f'<line x1="{X0}" x2="{X1}" y1="{y(last):.1f}" y2="{y(last):.1f}" stroke="{NAVY}" '
        'stroke-width="1" stroke-dasharray="2 3"/>'
    )
    out.append(f'<rect x="692" y="{y(last) - 8:.1f}" width="50" height="16" fill="{NAVY}"/>')
    out.append(
        f'<text x="717" y="{y(last) + 4:.1f}" fill="#fff" text-anchor="middle" font-weight="700">{pts(last)}</text>'
    )

    # Captions keep their order and are pushed apart, so two near levels never print on top of each other.
    labels.sort(key=lambda label: label[0])
    placed: list[float] = []
    for want, _, _ in labels:
        placed.append(max(want, (placed[-1] + 14) if placed else Y0 + 8))
    overflow = placed[-1] - (Y1 - 4) if placed else 0
    if overflow > 0:
        placed = [p - overflow for p in placed]
        for i in range(len(placed) - 2, -1, -1):
            placed[i] = min(placed[i], placed[i + 1] - 14)
    for (_, text, colour), at in zip(labels, placed, strict=True):
        out.append(f'<text x="750" y="{at + 4:.1f}" fill="{colour}" font-weight="700">{escape(text.strip())}</text>')

    out.append(f'<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="none" stroke="#ddd9cd"/>')
    out.append("</g></svg>")
    return Rendered(svg="\n".join(out), skipped=tuple(skipped))
