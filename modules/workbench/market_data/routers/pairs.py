"""Which pairs are collected, started and deleted — the operator's decisions."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)

from ..contract import (
    PairDeletionOut,
    Problem,
    TrackedPairOut,
    TrackPairRequest,
    TrackPairsResult,
)
from ..deletion import close_for_deletion, delete_pair_data, read_deletions
from ..models import ESTIMATED_BYTES_PER_CANDLE, Resolution
from ..reads import read_pairs
from ..take_on import take_on
from .deps import pool

router = APIRouter()


@router.get(
    "/pairs",
    tags=["tracking"],
    response_model=list[TrackedPairOut],
    summary="Which pairs are collected, and whether collection is happening",
)
async def pairs(request: Request, db=Depends(pool)) -> list[TrackedPairOut]:
    moment = datetime.now(UTC)
    async with db.acquire() as conn:
        decided = await read_pairs(
            conn, request.app.state.instruments, request.app.state.market_status, moment
        )

    return [
        TrackedPairOut(
            symbol=status.symbol,
            resolution=status.resolution,
            added_at=status.added_at,
            collect_from=status.collect_from,
            earliest_candle=status.earliest_candle,
            latest_candle=status.latest_candle,
            collection=collection,
            candle_count=status.candle_count,
            estimated_bytes=status.candle_count * ESTIMATED_BYTES_PER_CANDLE,
        )
        for status, collection in decided
    ]

@router.post(
    "/pairs",
    tags=["tracking"],
    response_model=TrackPairsResult,
    status_code=201,
    responses={422: {"model": Problem}},
    summary="Start collecting one or more pairs",
    description=(
        "Each pair is validated against the gateway independently, so one refusal — an "
        "unknown symbol, the tracked-pairs ceiling — never withholds the pairs that were "
        "fine. Accepting at least one pair that needed history behind it starts a "
        "collection job and returns its id; a request whose pairs were all already fully "
        "covered accepts them with no job. The original single-pair shape (`symbol`, "
        "`resolution`) still works and still means the configured default depth."
    ),
)
async def track_pairs(body: TrackPairRequest, request: Request) -> TrackPairsResult:
    outcome = await take_on(request.app.state, body.resolved_pairs(), body.collect_from)
    if outcome.job_id is None:
        # Every pair was refused. A single-pair request surfaces exactly the error it always did,
        # rather than a 201 with the refusal buried in a list of one.
        status, detail = outcome.first_refusal or (422, "no pairs given")
        raise HTTPException(status_code=status, detail=detail)
    return TrackPairsResult(results=outcome.results, job_id=outcome.job_id)


@router.delete(
    "/pairs/{symbol}",
    tags=["tracking"],
    response_model=PairDeletionOut,
    responses={404: {"model": Problem}},
    summary="Stop collecting a pair and delete its data",
    description=(
        "Stops collection, releases the provider connection, and removes every candle "
        "and coverage range this pair holds — irreversibly. A symbol whose minute "
        "series is deleted also loses the rollups computed from it. 404 for a pair not "
        "currently tracked, which deletes nothing."
    ),
)
async def delete_pair(
    symbol: str, request: Request, resolution: Resolution = Query(Resolution.MINUTE)
) -> PairDeletionOut:
    pool = request.app.state.pool
    async with pool.acquire() as conn:
        stopped = await close_for_deletion(conn, symbol, resolution)
    if stopped is None:
        raise HTTPException(
            status_code=404, detail=f"{symbol} {resolution.value} is not being collected"
        )

    # Between the two writes: the decision is already closed, so this is what actually stops a live
    # subscription — and the reason those two transactions cannot be one.
    await request.app.state.ingest.sync()

    async with pool.acquire() as conn:
        deletion = await delete_pair_data(conn, symbol, resolution)
    return PairDeletionOut.of(deletion)


@router.get(
    "/deletions",
    tags=["tracking"],
    response_model=list[PairDeletionOut],
    summary="Recorded deletions, newest first",
)
async def deletions(
    symbol: str | None = Query(None),
    resolution: Resolution | None = Query(None),
    db=Depends(pool),
) -> list[PairDeletionOut]:
    async with db.acquire() as conn:
        found = await read_deletions(conn, symbol, resolution)
    return [PairDeletionOut.of(deletion) for deletion in found]
