"""The value of one formula now (`strategies-tools`, "Wartość formuły z ceny bieżącej"): the language and the engine's own
evaluator, with every series ending on the period still being built. The one place the engine sees a forming candle —
a backtest and a signal never do — because a rule watching a price must see the price, not the last close."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np

from .archive import Archive
from .document import SCHEMA_VERSION, Checked, servable, validate
from .evaluate import Evaluator
from .problems import Problem
from .requirements import IndicatorKey, needs
from .series import PERIOD_SECONDS, Context, Series, epoch, moment
from .vocabulary import Indicator, Type

PATH = "formula"
_LET = "value"
# Bars a formula may reach behind the last one, as `strategy_signal`'s window: a rule looks every few seconds.
MAX_BARS_BACK = 2_000
TIMEOUT_SECONDS = 20.0


class FormulaRefused(Exception):
    def __init__(self, detail: str, problems: list[Problem] | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.problems = problems or []


@dataclass(frozen=True)
class Reading:
    value: float | None
    kind: Literal["number", "condition"]
    forming: bool
    bar_start: int
    as_of: int
    reason: str | None


def check(
    text: str, symbol: str, resolution: str, catalogue: Mapping[str, Indicator], tracked: set[tuple[str, str]]
) -> Checked:
    """The formula as the one `let` of a document that trades nothing. `let` is the place the language already keeps free
    of the position and the trade history, and a document is what the reader and the evaluator take."""
    raw = {
        "schema": SCHEMA_VERSION, "name": PATH, "symbol": symbol, "timeframe": resolution,
        "let": {_LET: text}, "entries": [{"side": "long", "when": "True"}],
        "exits": {"max_bars": 1}, "sizing": {"mode": "fixed_units", "value": 1},
    }
    checked, problems = validate(raw, catalogue, servable(tracked))
    if checked is None:
        raise FormulaRefused(f"the formula cannot be computed for {symbol} at {resolution}", [_named(p) for p in problems])
    deepest = needs(checked, {}, catalogue).deepest_seconds // PERIOD_SECONDS[resolution]
    if deepest > MAX_BARS_BACK:
        raise FormulaRefused(
            f"the formula reaches {deepest} {resolution} bars back, above the {MAX_BARS_BACK} a live value may read",
        )
    return checked


async def value(archive: Archive, symbol: str, resolution: str, text: str, now: int) -> Reading:
    catalogue, tracked = await archive.check_inputs()
    checked = check(text, symbol, resolution, catalogue, tracked)
    series, indicators, forming = await _read(archive, checked, catalogue, now)
    decision = series[(symbol, resolution)]
    if not len(decision):
        raise FormulaRefused(f"the archive holds no {resolution} candles for {symbol} in the window this formula reads")
    return await asyncio.wait_for(
        asyncio.to_thread(_last, checked, catalogue, series, indicators, forming[(symbol, resolution)], now),
        TIMEOUT_SECONDS,
    )


async def _read(
    archive: Archive, checked: Checked, catalogue: Mapping[str, Indicator], now: int
) -> tuple[dict[Context, Series], dict[IndicatorKey, np.ndarray], dict[Context, bool]]:
    required = needs(checked, {}, catalogue)
    series: dict[Context, Series] = {}
    forming: dict[Context, bool] = {}
    windows: dict[Context, tuple[int, int]] = {}
    for context in sorted(required.contexts):
        period = PERIOD_SECONDS[context[1]]
        end = (now // period + 1) * period
        start = end - period - required.warmup_seconds
        windows[context] = (start, end)
        rows: list[dict[str, Any]] = list((await archive.candles(context[0], context[1], moment(start), moment(end)))["candles"])
        live = await archive.forming(context[0], context[1])
        last = epoch(rows[-1]["time"]) if rows else None
        forming[context] = live is not None and live.get("close") is not None and (last is None or epoch(live["time"]) > last)
        if forming[context]:
            rows.append(live)  # type: ignore[arg-type]
        built = await asyncio.to_thread(Series.from_candles, context[1], rows)
        if forming[context]:
            # Known now, not at its period's end: so `x @ HOUR_4` on a later axis sees the hour still being built.
            built.available[-1] = now
        series[context] = built

    indicators: dict[IndicatorKey, np.ndarray] = {}
    for key in sorted(required.indicators, key=repr):
        target = series[key.context]
        start, end = windows[key.context]
        answer = await archive.indicator(
            key.context[0], key.context[1], moment(start), moment(end), key.id, dict(key.params),
            include_forming=forming[key.context],
        )
        line = np.array([np.nan if v is None else float(v) for v in answer["lines"].get(key.line) or []])
        moments = np.array([epoch(m) for m in answer["times"][: len(line)]], dtype=np.int64)
        values = np.full(len(target), np.nan)
        index = np.searchsorted(target.starts, moments)
        hit = (index < len(target)) & (target.starts[np.clip(index, 0, len(target) - 1)] == moments)
        values[index[hit]] = line[hit]
        indicators[key] = values
    return series, indicators, forming


def _last(
    checked: Checked,
    catalogue: Mapping[str, Indicator],
    series: Mapping[Context, Series],
    indicators: Mapping[IndicatorKey, np.ndarray],
    forming: bool,
    now: int,
) -> Reading:
    d = checked.document
    decision = series[(d.symbol, d.timeframe)]
    kind: Literal["number", "condition"] = "condition" if checked.let_types[_LET] is Type.CONDITION else "number"
    vector = Evaluator(checked, {}, catalogue, series, indicators).vector(checked.formulas[f"let.{_LET}"])
    last = vector[-1]
    bar_start = int(decision.starts[-1])
    as_of = now if forming else int(decision.available[-1])
    if kind == "condition":
        return Reading(1.0 if bool(last) else 0.0, kind, forming, bar_start, as_of, None)
    if np.isnan(last):
        reason = (
            "the formula has no value at the last bar: the archive holds too little history behind it, or a series it "
            "reads has no bar there yet"
        )
        return Reading(None, kind, forming, bar_start, as_of, reason)
    return Reading(float(last), kind, forming, bar_start, as_of, None)


def _named(problem: Problem) -> Problem:
    """A problem of the synthetic document as the caller wrote it: in the formula, never in a `let` they did not write."""
    path = PATH if problem.path == f"let.{_LET}" else problem.path
    return Problem(path, problem.message, column=problem.column, hint=problem.hint)
