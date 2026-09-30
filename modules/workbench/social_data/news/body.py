"""Where a headline's whole article stands, from the moment it is stored to the moment it is settled."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

from tc_runtime.db import Conn

from . import store
from .models import BodyState, FeedItem
from .sources import Feed, GuardianApi, NewsSource, Page

PENDING = "pending"
FETCHED = "fetched"
FAILED = "failed"
NOT_APPLICABLE = "not_applicable"

# After the first and the second failure; the third is the last. Waiting longer than these only makes a
# headline that is hours old wait for text nobody is reading it for.
RETRY_DELAYS = (timedelta(minutes=5), timedelta(minutes=30))
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1

# What the start settles at most this old; older is not worth the requests to a publisher.
BACKFILL_WINDOW = timedelta(days=3)


def initial(source: NewsSource, item: FeedItem, *, api_problem: str | None) -> BodyState:
    """The state a headline is stored in, decided by what its source declared and what the item carried."""
    match source.body:
        case Feed():
            if item.content:
                return BodyState(FETCHED, "feed")
            return BodyState(NOT_APPLICABLE, reason="the feed carries only a lead")
        case GuardianApi():
            if api_problem is not None:
                return BodyState(NOT_APPLICABLE, reason=api_problem)
            return BodyState(PENDING)
        case Page():
            return BodyState(PENDING)
        case None:
            return BodyState(NOT_APPLICABLE, reason="no way to the full text for this source")


def failure_after(attempts: int, at: datetime) -> tuple[bool, datetime | None]:
    """Given `attempts` including the one that just failed: whether it was the last, and when the next is."""
    if attempts >= MAX_ATTEMPTS:
        return True, None
    return False, at + RETRY_DELAYS[attempts - 1]


async def settle_backlog(
    conn: Conn, sources: Sequence[NewsSource], *, api_problem: str | None, now: datetime
) -> None:
    """At start: rows stored before this state existed, and rows whose route has since closed, get an honest
    state rather than waiting for a fetch that will never come. Disabled sources are left as they are."""
    enabled = [source for source in sources if source.enabled]
    await store.settle_pending(
        conn,
        feed=[s.id for s in enabled if isinstance(s.body, Feed)],
        api=[s.id for s in enabled if isinstance(s.body, GuardianApi)],
        no_way=[s.id for s in enabled if s.body is None],
        enabled=[s.id for s in enabled],
        api_problem=api_problem,
        older_than=now - BACKFILL_WINDOW,
    )
