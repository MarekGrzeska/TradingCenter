"""A strategy's labels — group, status, tags — and its origin: a description on the strategy's row, never a part of the
document, so a label changes no revision and no trial. No value of a status starts or checks anything."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal, get_args

from .problems import Problem

Status = Literal["new", "research", "watch", "candidate", "demo", "live", "rejected"]
STATUSES: tuple[str, ...] = get_args(Status)
OriginKind = Literal["operator", "agent", "automation"]

MAX_GROUP = 60
MAX_TAG = 32
MAX_TAGS = 12
# Strategies one label write may name — what one selection on the screen can reasonably hold.
MAX_STRATEGIES = 100


@dataclass(frozen=True)
class Origin:
    """Set when the strategy is created and never changed afterwards."""

    kind: OriginKind
    automation: str | None = None
    run_id: int | None = None


@dataclass(frozen=True)
class LabelChange:
    """`group` None leaves the group as it is and "" takes it away; tags are added and taken away, never replaced, so
    tagging twenty strategies at once keeps the tags each of them already has."""

    group: str | None = None
    status: str | None = None
    add_tags: Sequence[str] = ()
    remove_tags: Sequence[str] = ()

    @property
    def empty(self) -> bool:
        return self.group is None and self.status is None and not self.add_tags and not self.remove_tags


def tag(text: str) -> str:
    return text.strip().lower()


def group_name(text: str) -> str | None:
    """The group as written, without its edges; None for an empty one, which is no group. `FOMC` and `fomc` are one
    group: the case is kept as written, and the store compares without it."""
    return text.strip() or None


def check(change: LabelChange) -> list[Problem]:
    """What is wrong with the change itself, before any strategy is read."""
    problems: list[Problem] = []
    if change.empty:
        problems.append(Problem("labels", "nothing to change", hint="give group, status, add_tags or remove_tags"))
    if change.group is not None and len(change.group.strip()) > MAX_GROUP:
        problems.append(Problem("group", f"a group is at most {MAX_GROUP} characters"))
    if change.status is not None and change.status not in STATUSES:
        problems.append(Problem("status", f"`{change.status}` is not a status", hint=", ".join(STATUSES)))
    for field, tags in (("add_tags", change.add_tags), ("remove_tags", change.remove_tags)):
        for i, raw in enumerate(tags):
            if not 1 <= len(tag(raw)) <= MAX_TAG:
                problems.append(Problem(f"{field}[{i}]", f"a tag is 1 to {MAX_TAG} characters"))
    return problems


def tags_after(current: Iterable[str], change: LabelChange) -> list[str]:
    """The tags in the order they were given, each once; what is both added and taken away is taken away."""
    removed = {tag(t) for t in change.remove_tags}
    kept = [t for t in current if t not in removed]
    for added in map(tag, change.add_tags):
        if added not in removed and added not in kept:
            kept.append(added)
    return kept


def too_many_tags(strategy_id: int, name: str, tags: Sequence[str]) -> Problem | None:
    if len(tags) <= MAX_TAGS:
        return None
    return Problem(
        "add_tags", f"strategy {strategy_id} „{name}” would have {len(tags)} tags; a strategy has at most {MAX_TAGS}"
    )
