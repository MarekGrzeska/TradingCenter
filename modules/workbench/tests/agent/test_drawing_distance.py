"""The price against one drawing (`agent-chart-drawings`, "Rysunek daje regule alertu odległość ceny"): the arithmetic at
its lowest layer, then the source the alerts' catalogue is handed, over a real table."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from agent import store
from agent.models import ChartLevel, ChartSpan, ChartTrendline, ChartTrendlinePoint, ChartZone
from agent.tools import ToolOutcome, ToolOutcomeKind
from agent.tools.drawing_distance import line_at, measure
from alerts import conditions
from alerts.catalog import number_fields, usable
from workbench.alert_tools import AlertTools
from workbench.chart_tools import build_alert_server

MONDAY = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)


def test_a_level_below_the_price_is_measured_in_points_and_percent() -> None:
    found = measure(ChartLevel(price=21500.0), 21480.0, MONDAY)

    assert (found["distance"], found["abs_distance"], found["below"], found["above"]) == (-20.0, 20.0, 1, 0)
    assert found["distance_pct"] == pytest.approx(-20 / 21480 * 100)
    assert found["inside"] is None


@pytest.mark.parametrize(("price", "distance", "inside"), [(21420.0, 0.0, 1), (21470.0, 20.0, 0), (21390.0, -10.0, 0)])
def test_a_zone_is_zero_inside_and_measured_to_its_nearer_edge_outside(price: float, distance: float, inside: int) -> None:
    found = measure(ChartZone(top=21450.0, bottom=21400.0), price, MONDAY)

    assert (found["distance"], found["inside"], found["line"]) == (distance, inside, None)


def test_a_trend_line_is_extended_past_its_second_point() -> None:
    line = ChartTrendline(
        a=ChartTrendlinePoint(time=MONDAY, price=21000.0), b=ChartTrendlinePoint(time=MONDAY + timedelta(days=1), price=21100.0)
    )

    assert line_at(line, MONDAY + timedelta(days=2)) == pytest.approx(21200.0)


def test_crossing_a_level_upwards_turns_above_from_zero_to_one() -> None:
    level = ChartLevel(price=21500.0)

    assert [measure(level, price, MONDAY)["above"] for price in (21490.0, 21510.0)] == [0, 1]


class Archive:
    def __init__(self, *, close: float | None = 21480.0, kind: ToolOutcomeKind = ToolOutcomeKind.OK) -> None:
        self.close = close
        self.kind = kind

    async def call(self, name: str, arguments: dict) -> ToolOutcome:
        assert name == "get_last_price"
        if self.kind is not ToolOutcomeKind.OK:
            return ToolOutcome(self.kind, "the archive did not answer", 1)
        last = {"symbol": arguments["symbol"], "close": self.close, "time": MONDAY.isoformat() if self.close else None, "forming": True}
        return ToolOutcome(ToolOutcomeKind.OK, json.dumps({**last, "notes": [] if self.close else ["nothing is collected"]}), 1)


async def _drawn(db, symbol: str = "US100", geometry=None, *, hidden: bool = False) -> int:
    [written] = await store.add_drawings(db, session_id=None, symbol=symbol, geometries=[geometry or ChartLevel(price=21500.0)])
    if hidden:
        await store.set_drawings_hidden(db, symbol=symbol, ids=[written.id], hidden=True)
    return written.id


@pytest.mark.db
async def test_the_catalogue_offers_the_distance_with_its_numbers_and_a_hidden_drawing_is_measured(db, pool) -> None:
    drawing = await _drawn(db, hidden=True)
    tools = AlertTools({"chart": build_alert_server(pool, Archive())})

    [offered] = await tools.tools()
    answer = await tools.call("drawing_distance", {"symbol": "US100", "drawing_id": drawing})

    assert (offered.name, usable(offered)) == ("drawing_distance", True)
    assert {"distance", "abs_distance", "distance_pct", "above", "below", "inside"} <= set(number_fields(offered.output_schema))
    read = json.loads(answer.text)
    assert answer.kind == "ok" and (read["distance"], read["hidden"], read["forming"]) == (-20.0, True, True)


@pytest.mark.db
async def test_a_drawing_that_is_gone_another_instruments_or_a_span_is_refused(db, pool) -> None:
    on_eurusd = await _drawn(db, "EURUSD", ChartLevel(price=1.10))
    on_span = await _drawn(db, "US100", ChartSpan(start=MONDAY))
    tools = AlertTools({"chart": build_alert_server(pool, Archive())})

    gone = await tools.call("drawing_distance", {"symbol": "US100", "drawing_id": 999})
    elsewhere = await tools.call("drawing_distance", {"symbol": "US100", "drawing_id": on_eurusd})
    a_span = await tools.call("drawing_distance", {"symbol": "US100", "drawing_id": on_span})

    assert gone.kind == "refused" and "there is no drawing 999" in gone.text
    assert elsewhere.kind == "refused" and "stands on EURUSD" in elsewhere.text
    assert a_span.kind == "refused" and "time span has no price" in a_span.text


@pytest.mark.db
async def test_no_price_is_a_refusal_and_a_silent_archive_is_unavailable(db, pool) -> None:
    drawing = await _drawn(db)
    arguments = {"symbol": "US100", "drawing_id": drawing}

    uncollected = await AlertTools({"chart": build_alert_server(pool, Archive(close=None))}).call("drawing_distance", arguments)
    silent = await conditions.look(
        AlertTools({"chart": build_alert_server(pool, Archive(kind=ToolOutcomeKind.UNAVAILABLE))}),
        tool_name="drawing_distance", arguments=arguments, field_path="abs_distance", comparison="lte", threshold=20.0,
    )

    assert uncollected.kind == "refused" and "no price for US100" in uncollected.text
    # Not a refusal: a rule over a drawing is saved while the archive is down, and its look waits it out.
    assert silent.outcome == "unavailable"
