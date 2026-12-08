"""Headlines of a feed that announces are handed to the alerts package once each, and marked only once it took them;
yesterday's backlog and the feeds that do not announce are never handed over."""

from __future__ import annotations

from datetime import timedelta

import pytest

from social_data.alerts import NEWS_EVENT_TYPE, NewsAlerts, Unreachable
from social_data.news import store

from .builders import NOON, feed_item

pytestmark = pytest.mark.db


class Publisher:
    def __init__(self) -> None:
        self.sent: list[tuple[str, dict, str]] = []
        self.down = False

    async def announce(self) -> None:
        if self.down:
            raise Unreachable("no answer")

    async def publish(self, *, source_key: str, attributes: dict, text: str) -> None:
        if self.down:
            raise Unreachable("no answer")
        self.sent.append((source_key, attributes, text))


async def stored(pool, source: str, items, *, announce: bool) -> None:
    async with pool.acquire() as conn:
        await store.declare_sources(conn, [source])
        await store.insert_items(conn, source, items, seen_at=NOON, previous_fetch_at=None, announce=announce)


async def test_a_new_headline_of_an_announcing_feed_is_told_once_and_only_after_it_was_taken(pool) -> None:
    article = feed_item(
        "psv", title="Strategia PSV: NQ", publisher="Comparic.pl", url="https://comparic.pl/psv", published_at=NOON
    )
    await stored(pool, "comparic", [article, feed_item("old", published_at=NOON - timedelta(days=2))], announce=True)
    await stored(pool, "bbc-world", [feed_item("bbc", published_at=NOON)], announce=False)
    publisher = Publisher()
    told = NewsAlerts(pool, publisher)  # type: ignore[arg-type]

    publisher.down = True
    assert await told.run(NOON + timedelta(minutes=1)) == 0
    publisher.down = False
    assert await told.run(NOON + timedelta(minutes=2)) == 1
    assert await told.run(NOON + timedelta(minutes=3)) == 0

    [(key, attributes, text)] = publisher.sent
    assert key.startswith("news:")
    assert attributes == {
        "source": "comparic", "publisher": "Comparic.pl", "author": "", "title": "Strategia PSV: NQ",
        "url": "https://comparic.pl/psv",
    }
    assert text.startswith("Comparic.pl: Strategia PSV: NQ") and "https://comparic.pl/psv" in text
    assert NEWS_EVENT_TYPE == "social.news.arrived"
