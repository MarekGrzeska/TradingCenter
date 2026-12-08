"""The candles a figure is drawn from. This package may not import the archive, so it says what it needs
(`CandleSource`) and the assembly hands over a client of the archive's REST contract under `/market`, in this process."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

import httpx

from .figures import Candle, session_day


class CandlesUnavailable(Exception):
    """The archive did not answer, or answered with something other than candles. Never read as "it holds none"."""


class CandleSource(Protocol):
    async def tracked_symbols(self) -> set[str]: ...

    async def candles(self, symbol: str, resolution: str, start: datetime, end: datetime) -> list[Candle]: ...


class MarketCandles:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def _get(self, path: str, params: dict[str, str] | None = None) -> object:
        try:
            response = await self._client.get(path, params=params)
        except httpx.HTTPError as err:
            raise CandlesUnavailable(f"the candle archive did not answer {path}: {type(err).__name__}") from err
        if response.status_code != 200:
            raise CandlesUnavailable(f"the candle archive answered {path} with {response.status_code}")
        try:
            return response.json()
        except ValueError as err:
            raise CandlesUnavailable(f"the candle archive answered {path} with something that is not JSON") from err

    async def tracked_symbols(self) -> set[str]:
        answer = await self._get("/pairs")
        try:
            return {pair["symbol"] for pair in answer}  # type: ignore[union-attr]
        except (KeyError, TypeError) as err:
            raise CandlesUnavailable(f"the archive's pairs have a shape this package does not read: {err!r}") from err

    async def _series(self, symbol: str, resolution: str, start: datetime, end: datetime) -> list[Candle]:
        answer = await self._get(
            f"/candles/{symbol}", params={"resolution": resolution, "from": start.isoformat(), "to": end.isoformat()}
        )
        try:
            return [
                Candle(datetime.fromisoformat(c["time"]), c["open"], c["high"], c["low"], c["close"])
                for c in answer["candles"]  # type: ignore[index]
                if None not in (c["open"], c["high"], c["low"], c["close"])
            ]
        except (KeyError, TypeError, ValueError) as err:
            raise CandlesUnavailable(f"the candle archive's candles have a shape this package does not read: {err!r}") from err

    async def candles(self, symbol: str, resolution: str, start: datetime, end: datetime) -> list[Candle]:
        """Closed candles in `[start, end)`. A DAY series ends with the days from its last candle on rebuilt from H1, one
        per session: the archive's DAY candle of today does not exist until the session closes."""
        series = await self._series(symbol, resolution, start, end)
        if resolution != "DAY" or not series:
            return series
        hours = await self._series(symbol, "HOUR", series[-1].time, end)
        days: dict[str, list[Candle]] = {}
        for c in hours:
            days.setdefault(session_day(c.time), []).append(c)
        rebuilt = [
            Candle(
                datetime.fromisoformat(f"{day}T00:00:00+00:00"),
                h[0].open,
                max(c.high for c in h),
                min(c.low for c in h),
                h[-1].close,
            )
            for day, h in sorted(days.items())
        ]
        return series[:-1] + rebuilt if rebuilt else series
