"""The operator's decision to start collecting pairs, taken once for both doors to it: `POST /pairs` and the
`track_pairs` tool. A second copy is where the history boundary would drift again — see the clearing below."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from .contract import PairRequest, TrackedPairOut, TrackedPairResult
from .coverage import clear_history_boundary, earliest_reachable
from .jobs import FutureRequest, create_job, plan_chunks
from .tracking import LimitReached, TrackedPair, TrackingRefused, add_pair

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class TakeOn:
    results: list[TrackedPairResult]
    job_id: int | None
    # The first refusal and the status it maps to over HTTP; set whether or not anything was accepted.
    first_refusal: tuple[int, str] | None


async def take_on(state, wanted: list[PairRequest], collect_from: datetime | None) -> TakeOn:
    """Validate and track each pair on its own, so one refusal never withholds the rest; then one job for every
    accepted pair. `state` is the archive's `app.state`: pool, instruments, settings, ingest, job runner."""
    now = datetime.now(UTC)
    # Refused before anything is written: by `plan_chunks` the pairs would be tracked and ingest resynced.
    if collect_from is not None and collect_from > now:
        raise FutureRequest(f"{collect_from.isoformat()} is in the future; there is no history there")

    results: list[TrackedPairResult] = []
    accepted: list[TrackedPair] = []
    first_refusal: tuple[int, str] | None = None
    for pair_wanted in wanted:
        async with state.pool.acquire() as conn:
            try:
                pair = await add_pair(
                    conn,
                    state.instruments,
                    pair_wanted.symbol,
                    pair_wanted.resolution,
                    state.settings.max_tracked_pairs,
                    collect_from=collect_from,
                    default_bars=state.settings.default_backfill_bars,
                )
            except TrackingRefused as err:
                results.append(
                    TrackedPairResult(
                        symbol=pair_wanted.symbol, resolution=pair_wanted.resolution, refused=str(err)
                    )
                )
                if first_refusal is None:
                    first_refusal = (409 if isinstance(err, LimitReached) else 422, str(err))
                continue
        accepted.append(pair)
        results.append(
            TrackedPairResult(symbol=pair.symbol, resolution=pair.resolution, pair=TrackedPairOut.of(pair))
        )

    if not accepted:
        return TakeOn(results=results, job_id=None, first_refusal=first_refusal)

    # Collection starts now rather than at the next restart.
    await state.ingest.sync()

    async with state.pool.acquire() as conn:
        plans = []
        for pair in accepted:
            # A request reaching deeper than the recorded boundary *is* the instruction to measure it again. Read
            # from what this caller asked for: `pair.collect_from` is the deepest ever asked.
            if collect_from is not None:
                reachable = await earliest_reachable(conn, pair.symbol, pair.resolution)
                if reachable is not None and collect_from < reachable:
                    await clear_history_boundary(conn, pair.symbol, pair.resolution)
                    log.info(
                        "%s %s: asked for %s, below the recorded boundary %s — dropping it and measuring again",
                        pair.symbol,
                        pair.resolution.value,
                        collect_from.isoformat(),
                        reachable.isoformat(),
                    )
            pair_plans, _ = await plan_chunks(conn, pair.symbol, pair.resolution, pair.collect_from, now)
            plans.extend(pair_plans)
        job = await create_job(conn, collect_from or now, plans)
    state.job_runner.notify()

    return TakeOn(results=results, job_id=job.id, first_refusal=first_refusal)
