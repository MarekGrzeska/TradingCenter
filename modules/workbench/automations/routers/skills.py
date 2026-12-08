"""Skills over REST: the terminal's list, revisions and editor. A save here is the operator's."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Request, Response

from .. import skills
from ..contract import (
    SkillIn,
    SkillRevisionLineOut,
    SkillRevisionOut,
    SkillRevisionsOut,
    SkillSavedOut,
    SkillsOut,
    skill_item,
    skill_revision,
)
from .deps import INTEGER, REFUSALS, not_found, pool, refused, require_writer

router = APIRouter(tags=["skills"])

NAME = Path(min_length=1, max_length=64)


@router.get("/skills", response_model=SkillsOut)
async def list_skills(request: Request) -> SkillsOut:
    async with pool(request).acquire() as conn:
        return SkillsOut(skills=[skill_item(row) for row in await skills.listing(conn)])


@router.get("/skills/{name}", response_model=SkillRevisionOut, responses=REFUSALS)
async def read_skill(request: Request, name: str = NAME) -> SkillRevisionOut:
    """The newest revision, whole."""
    async with pool(request).acquire() as conn:
        try:
            return skill_revision(await skills.read(conn, name))
        except skills.SkillNotFound:
            raise not_found(f"the skill {name}") from None


@router.get("/skills/{name}/revisions", response_model=SkillRevisionsOut, responses=REFUSALS)
async def list_revisions(request: Request, name: str = NAME) -> SkillRevisionsOut:
    async with pool(request).acquire() as conn:
        try:
            rows = await skills.revisions(conn, name)
        except skills.SkillNotFound:
            raise not_found(f"the skill {name}") from None
    return SkillRevisionsOut(
        name=name,
        revisions=[
            SkillRevisionLineOut(
                revision=r["n"], author=r["author"], created_at=r["created_at"], size_bytes=r["size_bytes"]
            )
            for r in rows
        ],
    )


@router.get("/skills/{name}/revisions/{n}", response_model=SkillRevisionOut, responses=REFUSALS)
async def read_revision(request: Request, name: str = NAME, n: int = Path(ge=1, le=INTEGER)) -> SkillRevisionOut:
    async with pool(request).acquire() as conn:
        try:
            return skill_revision(await skills.read(conn, name, n))
        except skills.SkillNotFound:
            raise not_found(f"revision {n} of the skill {name}") from None


@router.put(
    "/skills/{name}",
    response_model=SkillSavedOut,
    responses=REFUSALS,
    dependencies=[Depends(require_writer)],
)
async def save_skill(request: Request, body: SkillIn, name: str = NAME):
    """A new revision by the operator, or the newest one when nothing changed."""
    draft = skills.SkillDraft(name=name, description=body.description, skill_md=body.skill_md, files=body.files)
    async with pool(request).acquire() as conn:
        try:
            saved = await skills.save(conn, draft, "operator")
        except skills.SkillRefused as err:
            return refused(f"the skill {name} was not saved", err.reasons)
    return SkillSavedOut(name=name, revision=saved.revision, created=saved.created)


@router.delete(
    "/skills/{name}",
    status_code=204,
    responses={**REFUSALS, 409: REFUSALS[422]},
    dependencies=[Depends(require_writer)],
)
async def delete_skill(request: Request, name: str = NAME):
    """Gone with every revision, unless an automation names it."""
    async with pool(request).acquire() as conn:
        try:
            await skills.delete(conn, name)
        except skills.SkillNotFound:
            raise not_found(f"the skill {name}") from None
        except skills.SkillRefused as err:
            return refused(f"the skill {name} was not deleted", err.reasons, status=409)
    return Response(status_code=204)
