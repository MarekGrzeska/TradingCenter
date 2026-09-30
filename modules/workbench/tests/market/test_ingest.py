from __future__ import annotations

import asyncio
import contextlib
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import market_data
from market_data.coverage import read_coverage
from market_data.errors import GatewayRefused, GatewayUnreachable
from market_data.gateway import CandleUpdate, FeedFailure, FeedState, FeedStatus, HistoryPage, Quote
from market_data.ingest import Backoff, Ingest, PairIngest, bars_to_close_gap, fill_gap
from market_data.models import Candle, CandleSource, Resolution
from market_data.rollups import bucket_start, read_derived
from market_data.store import read_candles, write_candles
from market_data.tracking import track, untrack

NOW = datetime(2026, 8, 7, 12, 0, tzinfo=UTC)
LIMIT = 20


def minute_candle(offset: int, source: CandleSource = CandleSource.HISTORY, **overrides):
    """A minute candle `offset` minutes before NOW."""
    return Candle(
        **{
            "symbol": "US100",
            "resolution": Resolution.MINUTE,
            "period_start": NOW - timedelta(minutes=offset),
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.5,
            "volume": 10.0,
            "source": source,
            **overrides,
        }
    )


class FakeHistory:
    """A gateway that records what it was asked for and answers with what it was given."""

    def __init__(self, candles=None, requests: int = 1, history_ended: bool = False, error=None):
        self.candles = candles if candles is not None else []
        self.requests = requests
        self.history_ended = history_ended
        self.error = error
        self.calls: list[tuple[str, Resolution, int]] = []
        # The `after` of each call, kept beside `calls` rather than inside it so the
        # assertions that predate a floor existing stay readable.
        self.floors: list[datetime | None] = []

    async def history(
        self,
        symbol: str,
        resolution: Resolution,
        bars: int,
        before: datetime | None = None,
        after: datetime | None = None,
    ) -> HistoryPage:
        self.calls.append((symbol, resolution, bars))
        self.floors.append(after)
        if self.error is not None:
            raise self.error
        # Deliberately *not* honouring `after`: the real gateway does, but the archive must not depend
        # on that, and a double that filtered would hide whether `fill_gap` keeps its own half.
        return HistoryPage(
            symbol=symbol,
            resolution=resolution,
            candles=sorted(self.candles, key=lambda c: c.period_start),
            requested=bars,
            requests=self.requests,
            history_ended=self.history_ended,
        )


def fake_feed(*batches):
    """A `subscribe` that yields each batch of messages, then ends, then ends again. Each connection
    consumes one batch, so a runaway loop runs out and shows up as a failure rather than a hang."""
    remaining = list(batches)
    opened: list[int] = []

    @asynccontextmanager
    async def subscribe_to(url, symbol, resolution, api_key) -> AsyncIterator:
        opened.append(1)
        batch = remaining.pop(0) if remaining else []

        async def messages():
            for message in batch:
                yield message

        yield messages()

    subscribe_to.opened = opened
    return subscribe_to


@pytest.fixture
async def pool(migrated_url: str):
    from market_data.db import pool as make_pool

    async with make_pool(migrated_url, max_size=5) as created:
        async with created.acquire() as conn:
            await conn.execute(
                "TRUNCATE candles, derived_candles, tracked_pairs, coverage_ranges, "
                "collection_jobs, collection_job_chunks, pair_deletions"
            )
        yield created


async def _tracked(
    pool,
    symbol: str = "US100",
    resolution: Resolution = Resolution.MINUTE,
    collect_from: datetime | None = None,
) -> None:
    """Every test that fills a pair needs a real tracked row, not only a fake `still_tracked`. Deep by
    default, so a test that does not care about the clamp keeps its pre-existing bar counts."""
    async with pool.acquire() as conn:
        await track(conn, symbol, resolution, LIMIT, collect_from=collect_from or DEEP)


# A collect_from deep enough that it never clips what `default_bars` alone would have
# asked for — what every test below uses unless it is specifically testing the clamp.
DEEP = NOW - timedelta(days=3650)


def test_a_pair_that_has_nothing_reaches_back_the_default() -> None:
    assert (
        bars_to_close_gap(Resolution.MINUTE, None, NOW, default_bars=5_000, collect_from=DEEP)
        == 5_000
    )


def test_a_current_pair_asks_for_nothing() -> None:
    # The newest closed candle is always up to one period old, because the current period has not
    # finished. Treating that as a gap would send a request every period, forever.
    latest = NOW - timedelta(minutes=1)
    assert (
        bars_to_close_gap(Resolution.MINUTE, latest, NOW, default_bars=5_000, collect_from=DEEP)
        == 0
    )


def test_a_pair_one_period_behind_asks_for_nothing() -> None:
    latest = NOW - timedelta(minutes=1, seconds=59)
    assert (
        bars_to_close_gap(Resolution.MINUTE, latest, NOW, default_bars=5_000, collect_from=DEEP)
        == 0
    )


def test_the_arithmetic_holds_because_the_running_period_is_never_stored() -> None:
    """The provider does have the current period, and for a while the archive stored it — which put
    `latest_candle` inside the running period, so the gap read as zero and the fill stopped asking."""
    assert (
        bars_to_close_gap(Resolution.DAY, NOW, NOW, default_bars=5_000, collect_from=DEEP) == 0
    ), "a period that has only just started is not a gap"
    assert (
        bars_to_close_gap(
            Resolution.DAY, NOW - timedelta(days=3), NOW, default_bars=5_000, collect_from=DEEP
        )
        == 4
    ), "and a pair three days behind still asks for what it missed"


def test_a_pair_behind_by_a_break_asks_for_what_it_missed() -> None:
    latest = NOW - timedelta(minutes=30)
    # Twenty-nine missing periods plus a little overlap, so the seam is covered twice
    # rather than nearly.
    assert (
        bars_to_close_gap(Resolution.MINUTE, latest, NOW, default_bars=5_000, collect_from=DEEP)
        == 31
    )


def test_the_gap_is_measured_in_the_pair_s_own_periods() -> None:
    latest = NOW - timedelta(hours=5)
    assert (
        bars_to_close_gap(Resolution.HOUR, latest, NOW, default_bars=5_000, collect_from=DEEP) == 6
    )
    assert (
        bars_to_close_gap(Resolution.DAY, latest, NOW, default_bars=5_000, collect_from=DEEP) == 0
    )


def test_a_request_is_never_larger_than_the_gateway_accepts() -> None:
    # The gateway refuses more than 50 000 with a validation error rather than clamping.
    assert (
        bars_to_close_gap(Resolution.MINUTE, None, NOW, default_bars=200_000, collect_from=DEEP)
        == 50_000
    )
    latest = NOW - timedelta(days=365)
    assert (
        bars_to_close_gap(Resolution.MINUTE, latest, NOW, default_bars=100, collect_from=DEEP)
        == 50_000
    )


def test_a_pair_with_nothing_collected_does_not_reach_past_collect_from() -> None:
    # collect_from is 10 days back; default_bars alone would ask for 5000 minutes, so this test's
    # collect_from is not the binding constraint — the next one is where the clamp bites.
    collect_from = NOW - timedelta(days=10)
    assert (
        bars_to_close_gap(
            Resolution.MINUTE, None, NOW, default_bars=5_000, collect_from=collect_from
        )
        == 5_000
    )


def test_an_explicit_shallow_collect_from_clamps_below_the_default() -> None:
    # DAY at default_bars=5000 would reach back years; collect_from asks for only 30
    # days, and MUST win.
    collect_from = NOW - timedelta(days=30)
    assert (
        bars_to_close_gap(Resolution.DAY, None, NOW, default_bars=5_000, collect_from=collect_from)
        == 30
    )


def test_a_pair_with_no_explicit_collect_from_is_unaffected() -> None:
    # The depth `default_collect_from` would compute for a pair given no explicit date: the two agree,
    # so the clamp is a no-op, matching behaviour before this change existed.
    collect_from = NOW - timedelta(minutes=5_000)
    assert (
        bars_to_close_gap(
            Resolution.MINUTE, None, NOW, default_bars=5_000, collect_from=collect_from
        )
        == 5_000
    )


@pytest.mark.db
async def test_a_start_after_a_break_fetches_the_missing_stretch(pool) -> None:
    """7.8, first half."""
    await _tracked(pool)
    async with pool.acquire() as conn:
        await write_candles(conn, [minute_candle(30)])
    history = FakeHistory([minute_candle(m) for m in range(1, 30)])

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert len(history.calls) == 1
    assert outcome.written == 29
    async with pool.acquire() as conn:
        assert len(await read_candles(conn, "US100", Resolution.MINUTE)) == 30


@pytest.mark.db
async def test_a_start_without_a_break_sends_no_request(pool) -> None:
    """7.8, second half — the half that costs the provider's budget when it is wrong."""
    await _tracked(pool)
    async with pool.acquire() as conn:
        await write_candles(conn, [minute_candle(1)])
    history = FakeHistory([minute_candle(m) for m in range(1, 30)])

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert history.calls == []
    assert outcome.requested == 0
    assert outcome.asked_the_provider is False


@pytest.mark.db
async def test_a_first_fill_reaches_back_the_configured_depth(pool) -> None:
    await _tracked(pool)
    history = FakeHistory([minute_candle(m) for m in range(1, 5)])

    await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert history.calls == [("US100", Resolution.MINUTE, 5_000)]


@pytest.mark.db
async def test_a_fill_is_one_request_however_deep(pool) -> None:
    # The gateway pages past the provider's ceiling itself and owns the rate gate. A
    # second pager here would drift from it and spend the budget twice.
    await _tracked(pool)
    history = FakeHistory([minute_candle(m) for m in range(1, 5)], requests=63)

    outcome = await fill_gap(
        pool, history, "US100", Resolution.MINUTE, default_bars=50_000, now=NOW
    )

    assert len(history.calls) == 1
    assert outcome.requests == 63  # what it cost upstream, passed through


@pytest.mark.db
async def test_a_fill_records_what_it_verified(pool) -> None:
    await _tracked(pool)
    history = FakeHistory([minute_candle(m) for m in range(1, 30)])

    await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    async with pool.acquire() as conn:
        [covered] = await read_coverage(conn, "US100", Resolution.MINUTE)
    assert covered.range_start == NOW - timedelta(minutes=29)
    # Up to the moment of the read, not the newest candle. Those differ when the market was shut for
    # the tail, and the shorter one would send this same request again tomorrow.
    assert covered.range_end >= NOW


@pytest.mark.db
async def test_the_end_of_provider_history_is_recorded_as_a_boundary(pool) -> None:
    await _tracked(pool)
    history = FakeHistory([minute_candle(m) for m in range(1, 5)], history_ended=True)

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert outcome.history_ended is True
    async with pool.acquire() as conn:
        [covered] = await read_coverage(conn, "US100", Resolution.MINUTE)
    assert covered.history_ended is True


@pytest.mark.db
async def test_a_minute_fill_folds_into_the_derived_resolutions(pool) -> None:
    await _tracked(pool)
    history = FakeHistory([minute_candle(m) for m in range(1, 20)])

    await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    async with pool.acquire() as conn:
        assert await read_derived(conn, "US100", Resolution.MINUTE_5)


@pytest.mark.db
async def test_an_empty_answer_verifies_nothing(pool) -> None:
    # The gateway pages backwards from now, so with no candles there is no telling how far back it
    # looked. Claiming coverage would be claiming to have checked a stretch nobody checked.
    await _tracked(pool)
    history = FakeHistory([])

    await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    async with pool.acquire() as conn:
        assert await read_coverage(conn, "US100", Resolution.MINUTE) == []


@pytest.mark.db
async def test_a_failed_fill_names_its_reason_and_does_not_raise(pool) -> None:
    # One pair's failure is not a reason to stop collecting the others, so it comes back as an
    # outcome rather than an exception — but it must not come back looking like success either.
    await _tracked(pool, "NOPE", Resolution.MINUTE)
    history = FakeHistory(error=GatewayRefused(404, "unknown symbol 'NOPE'"))

    outcome = await fill_gap(pool, history, "NOPE", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert outcome.failure is not None
    assert "unknown symbol" in outcome.failure
    assert outcome.written == 0


@pytest.mark.db
async def test_an_unreachable_gateway_is_reported_not_raised(pool) -> None:
    await _tracked(pool)
    history = FakeHistory(error=GatewayUnreachable("connection refused"))

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert outcome.failure is not None


@pytest.mark.db
async def test_a_gateway_refusal_records_no_coverage(pool) -> None:
    """specs/market-data-upstream-access: the gateway refusing a call must not be recorded as coverage.
    That would tell a future reader the range was verified when it was never read."""
    await _tracked(pool)
    history = FakeHistory(error=GatewayRefused(401, "missing or invalid caller key"))

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert outcome.covered_from is None
    assert outcome.covered_to is None
    async with pool.acquire() as conn:
        assert await read_coverage(conn, "US100", Resolution.MINUTE) == []


@pytest.mark.db
async def test_a_fill_for_a_pair_with_an_explicit_shallow_collect_from_does_not_reach_past_it(
    pool,
) -> None:
    """The incident this fix is for: an operator adds a pair with an explicit, recent collect_from, and
    the quiet fill reached back the configured default depth anyway — years further than asked."""
    collect_from = NOW - timedelta(days=30)
    await _tracked(pool, "US100", Resolution.DAY, collect_from=collect_from)
    history = FakeHistory([])

    await fill_gap(pool, history, "US100", Resolution.DAY, default_bars=5_000, now=NOW)

    [(_symbol, _resolution, bars)] = history.calls
    assert bars == 30  # not 5_000 — the depth this fix removes
    # And the moment is named as a moment, which a bar count cannot express for an instrument
    # that is not open around the clock.
    assert history.floors == [collect_from]


@pytest.mark.db
async def test_a_fill_stores_nothing_older_than_collect_from(pool) -> None:
    """The half the bar count cannot promise: `bars` counts candles and `collect_from` is a moment, so
    clamping the count is not honouring the date — only what reaches the archive proves which."""
    collect_from = NOW - timedelta(minutes=30)
    await _tracked(pool, collect_from=collect_from)
    # One inside the window, one a full hour old — before the pair was ever asked to reach back to.
    # The double deliberately does not filter, and the archive must not lean on the real one doing so.
    history = FakeHistory([minute_candle(5), minute_candle(60)])

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    async with pool.acquire() as conn:
        stored = await read_candles(conn, "US100", Resolution.MINUTE)
    assert [c.period_start for c in stored] == [NOW - timedelta(minutes=5)]
    assert outcome.written == 1


@pytest.mark.db
async def test_a_fill_does_not_store_the_period_still_running(pool) -> None:
    """The archive's oldest rule, finally with something to bite on: "no forming candle is stored" was
    keyed on a marking, and a history read never carried one, so the running period was archived."""
    await _tracked(pool)
    history = FakeHistory([minute_candle(2), minute_candle(1), minute_candle(0, forming=True)])

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    async with pool.acquire() as conn:
        stored = await read_candles(conn, "US100", Resolution.MINUTE)
    assert [c.period_start for c in stored] == [
        NOW - timedelta(minutes=2),
        NOW - timedelta(minutes=1),
    ]
    assert outcome.written == 2


@pytest.mark.db
async def test_the_period_still_running_was_verified_even_though_it_was_not_stored(
    pool,
) -> None:
    """Coverage records what was looked at, and the read did look at it. Narrowing the range to the
    stored candles would make the archive ask about the same stretch on every fill."""
    await _tracked(pool)
    history = FakeHistory([minute_candle(2), minute_candle(0, forming=True)])

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert outcome.covered_to is not None
    assert outcome.covered_to >= NOW


@pytest.mark.db
async def test_a_fill_of_nothing_but_a_running_period_writes_nothing(pool) -> None:
    await _tracked(pool)
    history = FakeHistory([minute_candle(0, forming=True)])

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert outcome.written == 0
    async with pool.acquire() as conn:
        assert await read_candles(conn, "US100", Resolution.MINUTE) == []


@pytest.mark.db
async def test_a_rollup_is_never_built_from_a_minute_still_running(pool) -> None:
    """Derived resolutions are computed from what is stored, so keeping the running minute out of the
    archive keeps it out of every bucket above it — wrong in the same silent way, one level up."""
    await _tracked(pool)
    bucket = NOW.replace(minute=(NOW.minute // 5) * 5, second=0, microsecond=0)
    minutes = [
        minute_candle(int((NOW - bucket).total_seconds() // 60) - offset) for offset in range(3)
    ]
    minutes[-1] = minutes[-1].model_copy(update={"forming": True})
    history = FakeHistory(minutes)

    await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    async with pool.acquire() as conn:
        stored = await read_candles(conn, "US100", Resolution.MINUTE)
        derived = await read_derived(conn, "US100", Resolution.MINUTE_5)
    assert all(c.period_start != minutes[-1].period_start for c in stored)
    for candle in derived:
        assert candle.minutes_present == sum(
            1
            for c in stored
            if bucket_start(c.period_start, Resolution.MINUTE_5) == candle.period_start
        )
        assert candle.complete is False


@pytest.mark.db
async def test_a_fill_for_a_pair_no_longer_tracked_requests_nothing(pool) -> None:
    # Not tracked at all — the same answer `fill_gap` gives a pair untracked in the
    # narrow window between `PairIngest`'s own `still_tracked()` check and this read.
    history = FakeHistory([minute_candle(1)])

    outcome = await fill_gap(pool, history, "US100", Resolution.MINUTE, default_bars=5_000, now=NOW)

    assert history.calls == []
    assert outcome.requested == 0


def test_an_outcome_reads_as_a_sentence() -> None:
    from market_data.ingest import FillOutcome

    current = FillOutcome(symbol="US100", resolution=Resolution.MINUTE, requested=0)
    assert "already current" in current.describe()

    filled = FillOutcome(
        symbol="US100", resolution=Resolution.MINUTE, requested=100, written=97, requests=3
    )
    assert "wrote 97" in filled.describe()
    assert "3 provider request" in filled.describe()

    failed = FillOutcome(
        symbol="US100", resolution=Resolution.MINUTE, requested=100, failure="the gateway refused"
    )
    assert "failed" in failed.describe()


@pytest.mark.db
async def test_fills_do_not_run_more_at_once_than_the_budget_allows(pool) -> None:
    """The gateway's rate gate is the provider's ten a second counted against the account,
    so the ceiling has to be held in one place every fill queues behind."""
    in_flight = 0
    peak = 0

    class SlowHistory(FakeHistory):
        async def history(self, symbol, resolution, bars, before=None, after=None):
            nonlocal in_flight, peak
            in_flight += 1
            peak = max(peak, in_flight)
            await asyncio.sleep(0.02)
            in_flight -= 1
            return await super().history(symbol, resolution, bars, before, after)

    for n in range(5):
        await _tracked(pool, f"SYM{n}", Resolution.MINUTE)
    limiter = asyncio.Semaphore(1)
    histories = [SlowHistory([minute_candle(1, symbol=f"SYM{n}")]) for n in range(5)]
    await asyncio.gather(
        *(
            fill_gap(
                pool,
                history,
                f"SYM{n}",
                Resolution.MINUTE,
                default_bars=100,
                limiter=limiter,
                now=NOW,
            )
            for n, history in enumerate(histories)
        )
    )

    assert peak == 1


@pytest.mark.db
async def test_a_larger_budget_lets_more_run(pool) -> None:
    # The budget is a setting rather than a hardcoded one-at-a-time, so it has to
    # actually be the thing controlling this.
    in_flight = 0
    peak = 0

    class SlowHistory(FakeHistory):
        async def history(self, symbol, resolution, bars, before=None, after=None):
            nonlocal in_flight, peak
            in_flight += 1
            peak = max(peak, in_flight)
            await asyncio.sleep(0.02)
            in_flight -= 1
            return await super().history(symbol, resolution, bars, before, after)

    for n in range(5):
        await _tracked(pool, f"SYM{n}", Resolution.MINUTE)
    limiter = asyncio.Semaphore(3)
    await asyncio.gather(
        *(
            fill_gap(
                pool,
                SlowHistory([minute_candle(1, symbol=f"SYM{n}")]),
                f"SYM{n}",
                Resolution.MINUTE,
                default_bars=100,
                limiter=limiter,
                now=NOW,
            )
            for n in range(5)
        )
    )

    assert peak == 3


@pytest.mark.db
async def test_deciding_not_to_fetch_never_waits_for_the_budget(pool) -> None:
    # The limiter is taken around the provider call only. A pair that needs nothing must
    # not queue behind another pair's deep fill just to discover that.
    await _tracked(pool)
    async with pool.acquire() as conn:
        await write_candles(conn, [minute_candle(1)])
    held = asyncio.Semaphore(1)
    await held.acquire()  # nothing can pass this

    outcome = await asyncio.wait_for(
        fill_gap(
            pool,
            FakeHistory([]),
            "US100",
            Resolution.MINUTE,
            default_bars=5_000,
            limiter=held,
            now=NOW,
        ),
        timeout=2,
    )

    assert outcome.requested == 0


@pytest.mark.db
async def test_a_closed_candle_from_the_feed_is_stored(pool) -> None:
    await _tracked(pool)
    tracked = [True, False]  # collect once, then the pair stops being tracked
    feed = fake_feed([CandleUpdate(candle=minute_candle(1, source=CandleSource.STREAM))])

    await PairIngest(
        pool=pool,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=_tracked_then_not(tracked),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=_no_sleep,
    ).run()

    async with pool.acquire() as conn:
        [stored] = await read_candles(conn, "US100", Resolution.MINUTE)
    assert stored.source is CandleSource.STREAM


@pytest.mark.db
async def test_a_forming_candle_from_the_feed_is_not_stored(pool) -> None:
    await _tracked(pool)
    forming = minute_candle(0, source=CandleSource.STREAM, forming=True)
    feed = fake_feed([CandleUpdate(candle=forming)])

    await PairIngest(
        pool=pool,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=_tracked_then_not([True, False]),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=_no_sleep,
    ).run()

    async with pool.acquire() as conn:
        assert await read_candles(conn, "US100", Resolution.MINUTE) == []


@pytest.mark.db
async def test_the_gateway_reporting_trouble_closes_the_gap_it_left(pool) -> None:
    """Caught on the live feed and invisible to every test that existed: a keepalive timeout upstream
    does not close the socket to us, so the loop never ends and the gap-closing never comes round."""
    await _tracked(pool)
    missed = [minute_candle(2), minute_candle(1)]
    history = FakeHistory(missed)
    feed = fake_feed(
        [
            FeedStatus(state=FeedState.CONNECTED),
            FeedFailure(message="sent 1011 (internal error) keepalive ping timeout"),
        ]
    )

    await PairIngest(
        pool=pool,
        history=history,
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=_tracked_then_not([True, True, False]),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=_no_sleep,
    ).run()

    # Twice: once at the top of the loop, once on hearing the gateway say it had trouble.
    assert len(history.calls) >= 2
    async with pool.acquire() as conn:
        stored = await read_candles(conn, "US100", Resolution.MINUTE)
    assert len(stored) == 2  # the stretch nobody was listening for came back


@pytest.mark.db
async def test_quotes_and_status_do_not_become_candles(pool) -> None:
    await _tracked(pool)
    feed = fake_feed(
        [
            FeedStatus(state=FeedState.CONNECTED),
            Quote(symbol="US100", at=NOW, bid=100.4, ask=100.6),
            FeedFailure(message="upstream hiccup"),
        ]
    )

    await PairIngest(
        pool=pool,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=_tracked_then_not([True, False]),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=_no_sleep,
    ).run()

    async with pool.acquire() as conn:
        assert await read_candles(conn, "US100", Resolution.MINUTE) == []


@pytest.mark.db
async def test_the_tracked_question_is_not_asked_per_message(pool) -> None:
    """Asked after every candle update it was 97% of the server's transactions: the cost of this
    question has to stay with the connection, not with the feed's rate."""
    await _tracked(pool)
    asked = 0

    async def still_tracked() -> bool:
        nonlocal asked
        asked += 1
        return asked == 1

    updates = [
        CandleUpdate(candle=minute_candle(0, source=CandleSource.STREAM, forming=True))
        for _ in range(50)
    ]
    await PairIngest(
        pool=pool,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=still_tracked,
        gateway_api_key="test-gateway-key",
        subscribe_to=fake_feed(updates),
        sleep=_no_sleep,
    ).run()

    assert asked == 2  # once before subscribing, once after the feed ended


@pytest.mark.db
async def test_a_dropped_feed_is_resumed_while_the_pair_is_tracked(pool) -> None:
    """7.2."""
    await _tracked(pool)
    feed = fake_feed([], [], [])  # three connections, each ending straight away
    delays: list[float] = []

    async def record(delay: float) -> None:
        delays.append(delay)

    await PairIngest(
        pool=pool,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=tracked_until_opened(feed, 3),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=record,
    ).run()

    assert len(feed.opened) == 3
    assert delays == [1.0, 2.0]  # growing, so an outage does not become a retry storm


@pytest.mark.db
async def test_the_wait_stops_growing_at_the_cap(pool) -> None:
    # A feed that comes back after an hour should be picked up in a minute, not an hour.
    backoff = Backoff(first=1.0, cap=4.0, factor=2.0)
    assert [backoff.next_delay() for _ in range(5)] == [1.0, 2.0, 4.0, 4.0, 4.0]


@pytest.mark.db
async def test_a_feed_that_produced_something_starts_over_from_the_first_delay(
    pool,
) -> None:
    backoff = Backoff(first=1.0, cap=60.0)
    backoff.next_delay()
    backoff.next_delay()

    backoff.reset()

    assert backoff.next_delay() == 1.0


@pytest.mark.db
async def test_a_resumed_subscription_closes_the_gap_it_left(pool) -> None:
    """7.5. Reconnecting without fetching leaves a hole that looks exactly like a market
    that was shut."""
    await _tracked(pool)
    async with pool.acquire() as conn:
        await write_candles(conn, [minute_candle(30)])
    history = FakeHistory([minute_candle(m) for m in range(1, 30)])
    feed = fake_feed([], [])

    await PairIngest(
        pool=pool,
        history=history,
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=tracked_until_opened(feed, 2),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=_no_sleep,
    ).run()

    # Once before the first subscription and once before the second: the second is the
    # gap the dropped connection left.
    assert len(history.calls) == 2


@pytest.mark.db
async def test_the_loop_ends_when_the_pair_stops_being_tracked(pool) -> None:
    feed = fake_feed([], [], [], [])

    await PairIngest(
        pool=pool,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=_tracked_then_not([False]),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=_no_sleep,
    ).run()

    assert feed.opened == []


def test_a_supplied_limiter_is_used_instead_of_a_private_one() -> None:
    # So a collection job runner can share the same fill budget rather than getting a second gate
    # that happens to allow the same count.
    shared = asyncio.Semaphore(3)
    ingest = Ingest(
        pool=None,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        default_bars=100,
        limiter=shared,
    )
    assert ingest._limiter is shared


def test_without_a_supplied_limiter_ingest_builds_its_own() -> None:
    ingest = Ingest(
        pool=None,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        default_bars=100,
        backfill_concurrency=2,
    )
    assert isinstance(ingest._limiter, asyncio.Semaphore)


@pytest.mark.db
async def test_every_tracked_pair_is_collected_from_a_cold_start(pool) -> None:
    """7.4."""
    async with pool.acquire() as conn:
        await track(conn, "US100", Resolution.MINUTE, LIMIT)
        await track(conn, "GOLD", Resolution.HOUR, LIMIT)

    ingest = Ingest(
        pool,
        FakeHistory([]),
        "ws://gateway.test/ws/stream",
        default_bars=100,
        subscribe_to=_never_ending_feed,
        sleep=_no_sleep,
        gateway_api_key="test-gateway-key",
    )
    await ingest.start()
    try:
        await asyncio.sleep(0.05)
        assert ingest.running == {
            ("US100", Resolution.MINUTE),
            ("GOLD", Resolution.HOUR),
        }
    finally:
        await ingest.stop()

    assert ingest.running == set()


@pytest.mark.db
async def test_a_pair_added_later_is_collected_without_a_restart(pool) -> None:
    ingest = Ingest(
        pool,
        FakeHistory([]),
        "ws://gateway.test/ws/stream",
        default_bars=100,
        subscribe_to=_never_ending_feed,
        sleep=_no_sleep,
        gateway_api_key="test-gateway-key",
    )
    await ingest.start()
    try:
        assert ingest.running == set()

        async with pool.acquire() as conn:
            await track(conn, "US100", Resolution.MINUTE, LIMIT)
        await ingest.sync()

        assert ingest.running == {("US100", Resolution.MINUTE)}
    finally:
        await ingest.stop()


@pytest.mark.db
async def test_an_untracked_pair_stops_being_collected(pool) -> None:
    async with pool.acquire() as conn:
        await track(conn, "US100", Resolution.MINUTE, LIMIT)

    ingest = Ingest(
        pool,
        FakeHistory([]),
        "ws://gateway.test/ws/stream",
        default_bars=100,
        subscribe_to=_never_ending_feed,
        sleep=_no_sleep,
        gateway_api_key="test-gateway-key",
    )
    await ingest.start()
    try:
        async with pool.acquire() as conn:
            await untrack(conn, "US100", Resolution.MINUTE)
        await ingest.sync()

        assert ingest.running == set()
    finally:
        await ingest.stop()


def tracked_until_opened(feed, times: int):
    """A `still_tracked` that keeps the loop going until the feed has been opened `times`. Counting
    connections rather than scripting booleans: a list encodes how the loop is written, not what is meant."""

    async def still_tracked() -> bool:
        return len(feed.opened) < times

    return still_tracked


def _tracked_then_not(answers: list[bool]):
    """For the tests that want exactly one pass, or none."""
    remaining = list(answers)

    async def still_tracked() -> bool:
        return remaining.pop(0) if remaining else False

    return still_tracked


async def _no_sleep(_delay: float) -> None:
    return None


@asynccontextmanager
async def _never_ending_feed(url, symbol, resolution, api_key):
    """A feed that stays open and says nothing, so a supervisor test is about supervision
    rather than about what the feed happened to send."""

    async def messages():
        while True:
            await asyncio.sleep(3600)
            yield  # pragma: no cover

    yield messages()


@pytest.mark.db
async def test_a_failing_fill_costs_one_pass_not_the_pair(pool) -> None:
    """Closing the gap reaches the database and the gateway, so it fails for the same reasons the feed
    does. It used to fail outside every handler, ending collection until a restart."""
    await _tracked(pool)
    calls = 0

    class ExplodingHistory(FakeHistory):
        async def history(self, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("the archive answered with a column that is not there")
            return await super().history(*args, **kwargs)

    feed = fake_feed([])
    await PairIngest(
        pool=pool,
        history=ExplodingHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        symbol="US100",
        resolution=Resolution.MINUTE,
        default_bars=100,
        still_tracked=_tracked_then_not([True, True, True, False]),
        gateway_api_key="test-gateway-key",
        subscribe_to=feed,
        sleep=_no_sleep,
    ).run()

    # It came back for a second pass rather than taking the pair down with it.
    assert calls == 2


async def test_a_pair_whose_task_dies_is_reported_and_started_again(caplog) -> None:
    started: list[tuple[str, Resolution]] = []
    ingest = Ingest(
        pool=None,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        default_bars=100,
    )

    async def dies() -> None:
        raise RuntimeError("something got past run()'s own guard")

    def start_pair(symbol: str, resolution: Resolution) -> None:
        started.append((symbol, resolution))
        task = asyncio.create_task(dies())
        task.add_done_callback(lambda t: ingest._pair_ended(symbol, resolution, t))
        ingest._tasks[(symbol, resolution)] = task

    ingest._start_pair = start_pair  # type: ignore[method-assign]
    supervisor_module = sys.modules[Ingest.__module__]
    monkeypatched = supervisor_module.REVIVE_DELAY_SECONDS
    supervisor_module.REVIVE_DELAY_SECONDS = 0
    ingest._pool = _PoolSayingTracked()
    try:
        with caplog.at_level(logging.ERROR):
            start_pair("US100", Resolution.MINUTE)
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            for _ in range(20):
                if len(started) > 1:
                    break
                await asyncio.sleep(0)
    finally:
        supervisor_module.REVIVE_DELAY_SECONDS = monkeypatched
        await ingest.stop()

    # The failure is named rather than being the quietest thing that ever happened.
    assert any("died" in r.message or "died" in r.getMessage() for r in caplog.records)
    assert len(started) == 2, "the pair must be started again, not merely mourned"


async def test_a_cancelled_pair_is_not_revived() -> None:
    """`_stop_pair` is the ordinary way this ends — an operator removing a pair must not
    have it started again three seconds later."""
    ingest = Ingest(
        pool=None,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        default_bars=100,
    )

    async def forever() -> None:
        await asyncio.sleep(3600)

    task = asyncio.create_task(forever())
    task.add_done_callback(lambda t: ingest._pair_ended("US100", Resolution.MINUTE, t))
    ingest._tasks[("US100", Resolution.MINUTE)] = task
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    await asyncio.sleep(0)

    assert ingest._revivals == set()


class _PoolSayingTracked:
    """A pool whose only job is to answer `is_tracked` with yes."""

    def acquire(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def fetchval(self, *args, **kwargs):
        return 1


class _PoolDownFor(_PoolSayingTracked):
    """The database of 13 September 2026: refusing connections for a while, then answering again."""

    def __init__(self, refusals: int) -> None:
        self.refusals = refusals

    async def __aenter__(self):
        if self.refusals > 0:
            self.refusals -= 1
            raise ConnectionRefusedError(111, "Connection refused")
        return self


def _ingest_recording_starts(pool) -> tuple[Ingest, list[tuple[str, Resolution]]]:
    started: list[tuple[str, Resolution]] = []
    ingest = Ingest(
        pool=pool,
        history=FakeHistory([]),
        stream_url="ws://gateway.test/ws/stream",
        default_bars=100,
    )
    ingest._start_pair = lambda symbol, resolution: started.append((symbol, resolution))  # type: ignore[method-assign]
    return ingest, started


@pytest.fixture
def supervisor_clock(monkeypatch):
    """The supervisor's two waits, shortened so a test runs through several of them."""
    module = sys.modules[Ingest.__module__]
    monkeypatch.setattr(module, "REVIVE_DELAY_SECONDS", 0.001)
    monkeypatch.setattr(module, "RECONCILE_INTERVAL_SECONDS", 0.02)
    return module


async def test_a_revival_outlasts_a_database_that_is_briefly_gone(supervisor_clock) -> None:
    ingest, started = _ingest_recording_starts(_PoolDownFor(refusals=2))

    await ingest._revive("US100", Resolution.HOUR)

    assert started == [("US100", Resolution.HOUR)], (
        "an unreadable list is not the answer 'untracked'"
    )


async def test_a_revival_that_cannot_read_the_list_hands_the_pair_on_instead_of_spinning(
    supervisor_clock, caplog
) -> None:
    ingest, started = _ingest_recording_starts(_PoolDownFor(refusals=1_000))

    with caplog.at_level(logging.WARNING):
        await asyncio.wait_for(ingest._revive("US100", Resolution.HOUR), timeout=1)

    assert started == []
    assert any("reconcile" in record.getMessage() for record in caplog.records)


@pytest.mark.db
async def test_a_pair_gone_from_ingest_is_collected_again_with_nobody_asking(
    pool, supervisor_clock
) -> None:
    async with pool.acquire() as conn:
        await track(conn, "US100", Resolution.HOUR, LIMIT)

    ingest = Ingest(
        pool,
        FakeHistory([]),
        "ws://gateway.test/ws/stream",
        default_bars=100,
        subscribe_to=_never_ending_feed,
        sleep=_no_sleep,
        gateway_api_key="test-gateway-key",
    )
    await ingest.start()
    try:
        # However it left — a revival that gave up, or something nobody has thought of yet.
        await ingest._stop_pair(("US100", Resolution.HOUR))
        assert ingest.running == set()

        for _ in range(100):
            if ingest.running:
                break
            await asyncio.sleep(0.01)

        assert ingest.running == {("US100", Resolution.HOUR)}
    finally:
        await ingest.stop()


def test_nothing_but_the_store_writes_candles_on_its_own() -> None:
    """`commit_candles` is the only way candles enter the archive. Its other two steps are what a caller
    doing the write by hand forgets, and neither omission fails anything — so this reads the imports."""
    package = Path(market_data.__file__).parent
    offenders = sorted(
        path.relative_to(package).as_posix()
        for path in package.rglob("*.py")
        if path.name != "store.py" and "write_candles" in path.read_text(encoding="utf-8")
    )
    assert offenders == [], (
        f"{offenders} reach `write_candles` directly; ingest goes through `commit_candles`, "
        "which also records the coverage and refreshes the rollups"
    )
