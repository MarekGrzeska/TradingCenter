"""The value of one formula now — read-only, and the one tool of this package a notification rule may watch
(`strategies-tools`). It reads the archive and writes nothing."""

from __future__ import annotations

import time
from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from .. import live
from ..archive import ArchiveUnavailable
from ..series import moment
from ._shared import READ_ONLY, ToolContext, refusal


class FormulaValueOut(BaseModel):
    symbol: str
    resolution: str
    formula: str
    value: float | None = Field(description="null with a reason")
    kind: Literal["number", "condition"]
    forming: bool = Field(description="the last bar is still being built")
    bar_start: str
    age_seconds: int
    reason: str | None = None


def register(mcp: FastMCP, ctx: ToolContext) -> None:
    @mcp.tool(annotations=READ_ONLY)
    async def formula_value(symbol: str, resolution: str, formula: str) -> FormulaValueOut:
        """A strategy-language formula computed now: price, indicators and `@` contexts end on the bar still being
        built. A condition gives 1 or 0; trade state and `p.*` are refused. Alert rules watch `value`: e.g.
        `abs(close - ema(12))` lte 20 = price within 20 points of EMA 12."""
        now = int(time.time())
        try:
            found = await live.value(ctx.state.archive, symbol, resolution, formula, now)
        except live.FormulaRefused as err:
            raise refusal(err.detail, err.problems) from None
        except (ArchiveUnavailable, TimeoutError) as err:
            raise refusal(f"the formula could not be computed: {err or 'it took too long'}") from None
        return FormulaValueOut(
            symbol=symbol, resolution=resolution, formula=formula, value=found.value, kind=found.kind,
            forming=found.forming, bar_start=moment(found.bar_start).isoformat().replace("+00:00", "Z"),
            age_seconds=max(0, now - found.as_of), reason=found.reason,
        )
