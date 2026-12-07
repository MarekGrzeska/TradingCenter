"""A formula's value now (`strategies-tools`, "Wartość formuły z ceny bieżącej"), at its lowest layer: the archive's REST
answered from a few rows in memory, one of them still forming."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx
import pytest

from strategies import live
from strategies.archive import Archive
from strategies.series import epoch

from .builders import CATALOGUE_WIRE
from .market import HOUR, MONDAY

# Tuesday 10:20 UTC: the 10:00 hour and the 10:20 minute are being built.
NOW = MONDAY + 34 * HOUR + 20 * 60


def _iso(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, tz=UTC).isoformat()


def _row(start: int, close: float) -> dict:
    return {"time": _iso(start), "open": close, "high": close, "low": close, "close": close}


class Market:
    """Minutes from 08:00 closing at 100, 101, 102 … up to 10:19, and an hour series built the same way."""

    def __init__(
        self, *, forming: bool = True, ema_line: float = 50.0, lines: dict[tuple[str, float], tuple[float, float]] | None = None
    ) -> None:
        self.forming = forming
        self.ema_line = ema_line
        # (indicator, period) → (every bar before the last, the last): the forming bar is where a line moves.
        self.lines = lines or {}
        self.indicator_bodies: list[dict] = []
        first = MONDAY + 32 * HOUR
        self.closed = {
            "MINUTE": [_row(t, 100.0 + i) for i, t in enumerate(range(first, NOW, 60))],
            "HOUR": [_row(t, 1000.0 + i) for i, t in enumerate(range(first, NOW - 20 * 60, HOUR))],
        }
        self.live = {"MINUTE": _row(NOW, 500.0), "HOUR": _row(NOW - 20 * 60, 2000.0)}

    def handler(self, request: httpx.Request) -> httpx.Response:
        path, params = request.url.path, request.url.params
        if path == "/indicators":
            return httpx.Response(200, json=CATALOGUE_WIRE)
        if path == "/pairs":
            return httpx.Response(200, json=[{"symbol": "US100", "resolution": r} for r in ("MINUTE", "HOUR")])
        if path == "/candles/US100":
            lo, hi = epoch(params["from"]), epoch(params["to"])
            rows = [r for r in self.closed[params["resolution"]] if lo <= epoch(r["time"]) < hi]
            return httpx.Response(200, json={"candles": rows, "uncovered": []})
        if path == "/candles/US100/forming":
            candle = self.live[params["resolution"]] if self.forming else None
            return httpx.Response(200, json={"state": "forming" if candle else "no_quotes", "candle": candle})
        if path == "/indicators/US100":
            body = json.loads(request.content)
            self.indicator_bodies.append(body)
            times = [r["time"] for r in self.closed[body["resolution"]]]
            if body["include_forming"]:
                times.append(self.live[body["resolution"]]["time"])
            [spec] = body["specs"]
            before, last = self.lines.get((spec["id"], spec["params"].get("period")), (10.0, self.ema_line))
            values = [before] * (len(times) - 1) + [last]
            result = {"id": spec["id"], "params": spec["params"], "settled": True, "lines": {spec["id"]: values}}
            return httpx.Response(200, json={"times": times, "results": [result], "forming": body["include_forming"]})
        return httpx.Response(404)

    def archive(self) -> Archive:
        return Archive(httpx.AsyncClient(transport=httpx.MockTransport(self.handler), base_url="http://market"))


async def _value(text: str, market: Market | None = None, resolution: str = "MINUTE") -> live.Reading:
    return await live.value((market or Market()).archive(), "US100", resolution, text, NOW)


async def test_the_last_point_is_the_forming_candle() -> None:
    found = await _value("close - close[1]")

    # 500 forming against the 10:19 minute, which closed at 100 + 139.
    assert found.value == pytest.approx(500.0 - 239.0)
    assert (found.forming, found.bar_start, found.as_of, found.kind) == (True, NOW, NOW, "number")


async def test_a_shut_market_answers_from_the_last_closed_bar() -> None:
    found = await _value("close", Market(forming=False))

    assert found.value == 239.0 and found.forming is False and found.as_of == NOW


async def test_a_condition_is_one_or_zero() -> None:
    assert (await _value("close > close[1]")).value == 1.0
    assert (await _value("close < close[1]")).value == 0.0


async def test_another_resolution_is_read_with_its_own_forming_period() -> None:
    found = await _value("close @ HOUR")

    assert found.value == 2000.0


async def test_an_indicator_is_asked_for_with_its_forming_period() -> None:
    market = Market(ema_line=480.0)

    found = await _value("abs(close - ema(12))", market)

    assert [body["include_forming"] for body in market.indicator_bodies] == [True]
    assert found.value == pytest.approx(20.0)


async def test_trade_state_is_refused_where_it_was_written() -> None:
    with pytest.raises(live.FormulaRefused) as refused:
        await _value("close - entry_price")

    [problem] = refused.value.problems
    assert problem.path == "formula" and problem.column == 9


async def test_an_unknown_name_is_refused_with_the_name() -> None:
    with pytest.raises(live.FormulaRefused) as refused:
        await _value("abs(close - emaa(12))")

    [problem] = refused.value.problems
    assert problem.path == "formula" and "emaa" in problem.message


async def test_a_formula_reaching_too_far_back_is_refused() -> None:
    with pytest.raises(live.FormulaRefused, match="2500 MINUTE bars back"):
        await _value("highest(close, 2500)")


async def test_two_averages_crossing_on_the_forming_bar() -> None:
    market = Market(lines={("ema", 12): (10.0, 480.0), ("ema", 26): (20.0, 470.0)})

    assert (await _value("crosses_above(ema(12), ema(26))", market)).value == 1.0


async def test_distance_measured_in_atr() -> None:
    market = Market(lines={("ema", 20): (10.0, 480.0), ("atr", 14): (1.0, 5.0)})

    assert (await _value("(close - ema(20)) / atr(14)", market)).value == pytest.approx(4.0)
