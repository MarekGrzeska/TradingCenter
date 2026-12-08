"""A figure is a pure function of its candles and marks: the golden file is the picture the PSV analyses carried when
`psv.py svg` drew them, and a change to it is a change of what the operator sees."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from automations.figures import Candle, Figure, Mark, render

GOLDEN = Path(__file__).parent / "golden" / "figure.svg"
T0 = datetime(2026, 12, 1, tzinfo=UTC)


def hourly(count: int = 120) -> list[Candle]:
    series, price = [], 25000.0
    for i in range(count):
        close = price + 80 * math.sin(i / 5) + (i % 7 - 3) * 9
        high = max(price, close) + 30 + (i % 5) * 4
        low = min(price, close) - 25 - (i % 3) * 6
        series.append(Candle(T0 + timedelta(hours=i), price, high, low, close))
        price = close
    return series


def figure(*marks: Mark) -> Figure:
    return Figure("FIG1", "US100", "HOUR", T0, None, "US100 H1", marks)


MARKS = (
    Mark("level", "call wall", "--color-drawing-1", price=25100, start=datetime(2026, 12, 2, tzinfo=UTC)),
    Mark("zone", "strefa", "--color-drawing-2", top=24950, bottom=24900, start=datetime(2026, 12, 3, tzinfo=UTC)),
    Mark("level", "daleko", price=30000),
)


def test_the_same_candles_and_marks_draw_the_golden_figure_and_name_what_lies_off_it() -> None:
    rendered = render(figure(*MARKS), hourly())

    assert rendered.svg == GOLDEN.read_text(encoding="utf-8").rstrip("\n")
    assert rendered.skipped == ("daleko",)


def test_a_caption_is_text_never_markup() -> None:
    rendered = render(figure(Mark("level", '<b onmouseover="x">', price=25000)), hourly())

    assert "<b " not in rendered.svg and "&lt;b onmouseover=&quot;x&quot;&gt;" in rendered.svg


def test_no_candles_is_no_figure() -> None:
    with pytest.raises(ValueError):
        render(figure(), [])
