"""Every feed this archive reads, as data. Adding one is a line here, reviewed like any change — which is the
determinism the collector is for: nothing decides at runtime what gets fetched.

Measured on 29 September 2026 (`docs/zrodla-newsow.html`): each answered 200 to this module's own User-Agent."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_INTERVAL_SECONDS = 120

# Not an official API and no validators on the answer, so every fetch is a full one: asked less often.
GOOGLE_NEWS_INTERVAL_SECONDS = 180


def _google_news(query: str) -> str:
    return f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"


@dataclass(frozen=True, slots=True)
class Feed:
    """The feed itself carries the whole article."""


@dataclass(frozen=True, slots=True)
class GuardianApi:
    """The publisher's own API, asked with the item's path."""


@dataclass(frozen=True, slots=True)
class Page:
    """The article's page, fetched only from these hosts: the item's link comes from someone else's document."""

    hosts: tuple[str, ...]


Body = Feed | GuardianApi | Page


@dataclass(frozen=True, slots=True)
class NewsSource:
    """`id` is what a headline and a state row are filed under, so it never changes once deployed.
    `publisher` is only what a screen shows; an aggregator's items carry their own.

    A disabled source is neither fetched nor shown, and what was collected stays until retention: enabling it
    again is this flag. `body` is where the whole article comes from, `None` where nowhere allows it."""

    id: str
    publisher: str
    url: str
    interval_seconds: int = DEFAULT_INTERVAL_SECONDS
    enabled: bool = True
    body: Body | None = None


SOURCES: tuple[NewsSource, ...] = (
    # Off: its terms forbid automated collection, and the feed's lead is all the archive may have.
    NewsSource(
        "aljazeera", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", enabled=False
    ),
    # Off: the link leads to a consent page, not to the publisher, and decoding it is not something we do.
    NewsSource(
        "google-news-iran",
        "Google News",
        _google_news("Iran+when:1h"),
        GOOGLE_NEWS_INTERVAL_SECONDS,
        enabled=False,
    ),
    NewsSource(
        "google-news-hormuz",
        "Google News",
        _google_news("(Hormuz+OR+IRGC+OR+%22Iran+talks%22)+when:1h"),
        GOOGLE_NEWS_INTERVAL_SECONDS,
        enabled=False,
    ),
    NewsSource(
        "tehrantimes",
        "Tehran Times",
        "https://www.tehrantimes.com/rss",
        body=Page(("www.tehrantimes.com",)),
    ),
    # Off: the article page answers with an interstitial redirecting by script, a bot check we do not cross.
    NewsSource("irna", "IRNA", "https://en.irna.ir/rss", enabled=False),
    # Its own feed answers 403 from Azure's addresses (Cloudflare) and works from a home one, so it is not a User-Agent
    # problem and not one to route around.
    NewsSource(
        "google-news-timesofisrael",
        "Google News",
        _google_news("site:timesofisrael.com+(Iran+OR+Israel+OR+Hormuz+OR+Hezbollah)+when:1d"),
        GOOGLE_NEWS_INTERVAL_SECONDS,
        enabled=False,
    ),
    # The feed's links are live-blog entries, so the text is short by nature.
    NewsSource(
        "middleeasteye",
        "Middle East Eye",
        "https://www.middleeasteye.net/rss",
        body=Page(("www.middleeasteye.net",)),
    ),
    NewsSource(
        "guardian-iran",
        "The Guardian",
        "https://www.theguardian.com/world/iran/rss",
        body=GuardianApi(),
    ),
    NewsSource(
        "guardian-middleeast",
        "The Guardian",
        "https://www.theguardian.com/world/middleeast/rss",
        body=GuardianApi(),
    ),
    NewsSource(
        "iranintl",
        "Iran International",
        "https://www.iranintl.com/en/feed",
        body=Page(("www.iranintl.com",)),
    ),
    NewsSource(
        "nyt-world",
        "The New York Times",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        enabled=False,
    ),
    NewsSource(
        "nyt-middleeast",
        "The New York Times",
        "https://rss.nytimes.com/services/xml/rss/nyt/MiddleEast.xml",
        enabled=False,
    ),
    NewsSource("axios", "Axios", "https://api.axios.com/feed/", body=Feed()),
    NewsSource(
        "bbc-middleeast",
        "BBC",
        "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml",
        enabled=False,
    ),
    NewsSource("bbc-world", "BBC", "https://feeds.bbci.co.uk/news/world/rss.xml", enabled=False),
)

BY_ID: dict[str, NewsSource] = {source.id: source for source in SOURCES}
ENABLED: tuple[NewsSource, ...] = tuple(source for source in SOURCES if source.enabled)
ENABLED_IDS: list[str] = [source.id for source in ENABLED]
