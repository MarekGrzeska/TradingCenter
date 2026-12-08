"""Artifacts over REST: what the terminal and the iPhone app list and open, and the operator's delete. No route saves
one: an artifact comes from a run or from the operator's agent, through the tools."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from .. import artifacts
from ..contract import (
    ArtifactBodyOut,
    ArtifactsOut,
    CollectionOut,
    CollectionsOut,
    artifact,
    artifact_page,
)
from .deps import BIGINT, REFUSALS, not_found, pool, require_writer

router = APIRouter(tags=["artifacts"])


@router.get("/artifacts", response_model=ArtifactsOut)
async def list_artifacts(
    request: Request,
    collection: str | None = Query(default=None, max_length=64),
    before: int | None = Query(default=None, ge=1, le=BIGINT),
    limit: int = Query(default=50, ge=1, le=artifacts.MAX_PAGE),
) -> ArtifactsOut:
    """Newest first, without bodies."""
    async with pool(request).acquire() as conn:
        found = await artifacts.listing(conn, collection=collection, before=before, limit=limit)
    return artifact_page(found, limit)


@router.get("/artifact-collections", response_model=CollectionsOut)
async def list_collections(request: Request) -> CollectionsOut:
    async with pool(request).acquire() as conn:
        rows = await artifacts.collections(conn)
    return CollectionsOut(
        collections=[CollectionOut(collection=r["collection"], artifacts=r["artifacts"], latest=r["latest"]) for r in rows]
    )


@router.get("/artifacts/{artifact_id}", response_model=ArtifactBodyOut, responses=REFUSALS)
async def read_artifact(request: Request, artifact_id: int = Path(ge=1, le=BIGINT)) -> ArtifactBodyOut:
    """The description and the body, as data."""
    async with pool(request).acquire() as conn:
        try:
            description, body = await artifacts.read(conn, artifact_id)
        except artifacts.ArtifactNotFound:
            raise not_found(f"the artifact {artifact_id}") from None
    return ArtifactBodyOut(artifact=artifact(description), body=body)


@router.delete(
    "/artifacts/{artifact_id}", status_code=204, responses=REFUSALS, dependencies=[Depends(require_writer)]
)
async def delete_artifact(request: Request, artifact_id: int = Path(ge=1, le=BIGINT)):
    """The operator's alone: no tool deletes an artifact."""
    async with pool(request).acquire() as conn:
        try:
            await artifacts.delete(conn, artifact_id)
        except artifacts.ArtifactNotFound:
            raise not_found(f"the artifact {artifact_id}") from None
    return Response(status_code=204)
