"""The store puts a page together: the style, the body, and each figure where its marker stands — or says every reason
it cannot, telling an archive that did not answer from one that holds nothing."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from automations.artifacts import ArtifactRefused
from automations.candles import CandlesUnavailable, MarketCandles
from automations.compose import compose
from automations.figures import Candle, Figure, Mark
from automations.html_check import html_problems

from .test_figures import T0, hourly

NOW = datetime(2026, 12, 9, 6, tzinfo=UTC)


class FakeCandles:
    def __init__(self, series: list[Candle] | None = None, *, down: bool = False) -> None:
        self.series = hourly() if series is None else series
        self.down = down

    async def tracked_symbols(self) -> set[str]:
        if self.down:
            raise CandlesUnavailable("the candle archive did not answer /pairs: ConnectError")
        return {"US100"}

    async def candles(self, symbol: str, resolution: str, start: datetime, end: datetime) -> list[Candle]:
        return self.series


def fig(name: str, symbol: str = "US100", *marks: Mark) -> Figure:
    return Figure(name, symbol, "HOUR", T0, None, f"{symbol} H1", marks)


async def test_two_figures_stand_where_their_markers_are_in_a_page_the_store_accepts() -> None:
    body = "<main><h1>PSV</h1><figure>@@FIG1@@</figure><figure>@@FIG2@@</figure></main>"
    far = Mark("level", "daleko", price=40000)

    composed = await compose("PSV 9.12", body, "house", [fig("FIG1"), fig("FIG2", "US100", far)], FakeCandles(), now=NOW)

    assert composed.document.startswith("<!DOCTYPE html>") and "<title>PSV 9.12</title>" in composed.document
    assert composed.document.count("<svg ") == 2 and "@@" not in composed.document
    assert "--paper: #fcfbf7" in composed.document
    assert composed.skipped == ["FIG2: daleko"]
    assert html_problems(composed.document) == []


async def test_every_shape_fault_is_named_before_the_archive_is_asked() -> None:
    body = "<html><body>@@FIG1@@ @@FIG3@@</body></html>"

    with pytest.raises(ArtifactRefused) as refused:
        await compose("t", body, "plain", [fig("FIG1"), fig("FIG2")], FakeCandles(down=True), now=NOW)

    assert refused.value.reasons == [
        "there is no style 'plain'; the styles are: house",
        "body_html is what goes inside <body>; the store writes <html>, <head> and <body> around it",
        "@@FIG3@@ is in the body, but no figure is called FIG3",
        "the figure FIG2 has no @@FIG2@@ in the body to stand in",
    ]


@pytest.mark.parametrize(
    ("source", "reason"),
    [
        (FakeCandles(down=True), "the archive did not answer"),
        (FakeCandles([]), "the archive holds no HOUR candles of US100"),
        (None, "the candle archive is not part of this process"),
    ],
)
async def test_an_archive_that_did_not_answer_is_not_one_that_holds_nothing(source, reason) -> None:
    with pytest.raises(ArtifactRefused, match=reason):
        await compose("t", "@@FIG1@@", "house", [fig("FIG1")], source, now=NOW)


async def test_an_instrument_the_archive_does_not_collect_is_refused_by_name() -> None:
    with pytest.raises(ArtifactRefused, match="the archive does not collect DE40"):
        await compose("t", "@@FIG1@@", "house", [fig("FIG1", "DE40")], FakeCandles(), now=NOW)


async def test_the_forming_day_is_rebuilt_from_hours_one_candle_per_session() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.params["resolution"] == "DAY":
            days = [("2026-12-07T00:00:00Z", 100, 110, 90, 105), ("2026-12-08T00:00:00Z", 105, 106, 104, 105)]
            return httpx.Response(200, json={"candles": [dict(zip(("time", "open", "high", "low", "close"), d)) for d in days]})
        # 23:00 UTC belongs to the next session: two sessions here, never merged into one.
        hours = [("2026-12-08T00:00:00Z", 105, 120, 101, 118), ("2026-12-08T21:00:00Z", 118, 119, 99, 100),
                 ("2026-12-08T23:00:00Z", 100, 102, 98, 101)]
        return httpx.Response(200, json={"candles": [dict(zip(("time", "open", "high", "low", "close"), h)) for h in hours]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(answer), base_url="http://market")
    series = await MarketCandles(client).candles("US100", "DAY", T0, NOW)

    assert [(c.time.day, c.open, c.high, c.low, c.close) for c in series] == [
        (7, 100, 110, 90, 105), (8, 105, 120, 99, 100), (9, 100, 102, 98, 101)
    ]
