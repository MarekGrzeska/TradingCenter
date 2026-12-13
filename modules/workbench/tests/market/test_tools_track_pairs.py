"""`track_pairs`: the operator's decision to collect, taken from a conversation. The decision itself is
`take_on`'s and is covered over REST in `test_pairs.py`; here only what the tool adds — its arguments,
its refusals, and that the decision reaches the archive."""

from __future__ import annotations

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from market_data.mcp_app import build_server
from market_data.models import Resolution

SEVEN = ["WEEK", "DAY", "HOUR_4", "HOUR", "MINUTE_15", "MINUTE_5", "MINUTE"]


class _RefusesWeekly:
    async def is_collectable(self, symbol: str, resolution: Resolution) -> bool:
        return resolution is not Resolution.WEEK

    async def is_market_open(self, symbol: str) -> bool | None:
        return None


@pytest.mark.db
async def test_seven_resolutions_back_to_the_start_of_history(api, app) -> None:
    server = build_server(app)

    _content, out = await server.call_tool(
        "track_pairs", {"symbol": "US500", "resolutions": SEVEN, "collect_from": "1990-01-01"}
    )

    assert [row["resolution"] for row in out["results"]] == SEVEN
    assert all(row["refused"] is None for row in out["results"])
    assert out["job_id"] is not None
    tracked = (await api.get("/pairs")).json()
    assert {(p["symbol"], p["resolution"]) for p in tracked} == {("US500", r) for r in SEVEN}
    assert {p["collect_from"][:10] for p in tracked} == {"1990-01-01"}
    assert app.state.ingest.syncs == 1
    assert app.state.job_runner.notifications == 1


@pytest.mark.db
async def test_one_refused_resolution_keeps_the_others(api, app) -> None:
    app.state.instruments = _RefusesWeekly()

    _content, out = await build_server(app).call_tool(
        "track_pairs", {"symbol": "US500", "resolutions": ["WEEK", "DAY"]}
    )

    by_resolution = {row["resolution"]: row["refused"] for row in out["results"]}
    assert by_resolution["DAY"] is None
    assert "no candles for US500 at WEEK" in by_resolution["WEEK"]
    assert [p["resolution"] for p in (await api.get("/pairs")).json()] == ["DAY"]


async def test_a_moment_in_the_future_is_refused_before_anything_is_written(tool_server) -> None:
    with pytest.raises(ToolError) as refused:
        await tool_server.call_tool(
            "track_pairs", {"symbol": "US500", "resolutions": ["DAY"], "collect_from": "2999-01-01"}
        )

    assert "in the future" in str(refused.value)


async def test_a_moment_that_is_not_one_is_refused(tool_server) -> None:
    with pytest.raises(ToolError) as refused:
        await tool_server.call_tool(
            "track_pairs", {"symbol": "US500", "resolutions": ["DAY"], "collect_from": "dawno temu"}
        )

    assert "not an ISO-8601 moment" in str(refused.value)
