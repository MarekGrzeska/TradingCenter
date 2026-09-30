"""A publisher's article page, fetched from the host the source declared and nowhere else, and reduced to its text.

The item's link comes out of someone else's document, so it is never followed as given: a feed that could name
any address could make this process ask any address, an internal one included."""

from __future__ import annotations

import asyncio
from urllib.parse import urljoin, urlsplit

import httpx
import trafilatura

# Larger than any article page measured, by a margin; beyond it the answer is not an article.
MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_TEXT_CHARS = 200_000
MIN_ARTICLE_CHARS = 400
MAX_REDIRECTS = 1

_REFUSALS = {401, 403, 429, 451}


class BodyUnavailable(Exception):
    """The whole article cannot be had. `final`: asking again would not change the answer."""

    def __init__(self, reason: str, *, final: bool) -> None:
        super().__init__(reason)
        self.reason = reason
        self.final = final


def checked(url: str | None, hosts: tuple[str, ...]) -> str:
    """The address, if and only if it is https, on a declared host, on port 443, and carries no credentials."""
    if not url:
        raise BodyUnavailable("the item has no link", final=True)
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise BodyUnavailable("link outside the source", final=True) from None
    if (
        parts.scheme != "https"
        or (parts.hostname or "").lower() not in hosts
        or port not in (None, 443)
        or parts.username is not None
        or parts.password is not None
    ):
        raise BodyUnavailable("link outside the source", final=True)
    return url


async def fetch_html(client: httpx.AsyncClient, url: str | None, hosts: tuple[str, ...]) -> str:
    """The client MUST NOT follow redirects itself: each hop is checked by the same rule as the first."""
    target = checked(url, hosts)
    for hop in range(MAX_REDIRECTS + 1):
        try:
            async with client.stream("GET", target, follow_redirects=False) as response:
                if response.is_redirect:
                    if hop == MAX_REDIRECTS:
                        raise BodyUnavailable("too many redirects", final=True)
                    location = response.headers.get("Location", "")
                    target = checked(urljoin(target, location), hosts)
                    continue
                if response.status_code in _REFUSALS:
                    raise BodyUnavailable(f"refused: HTTP {response.status_code}", final=True)
                if not response.is_success:
                    raise BodyUnavailable(f"HTTP {response.status_code}", final=False)
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_PAGE_BYTES:
                        raise BodyUnavailable("page larger than 2 MB", final=True)
                encoding = response.encoding or "utf-8"
        except httpx.HTTPError as err:
            raise BodyUnavailable(str(err) or type(err).__name__, final=False) from err
        return bytes(body).decode(encoding, errors="replace")
    raise BodyUnavailable("too many redirects", final=True)  # pragma: no cover


def _extract(html: str) -> str | None:
    return trafilatura.extract(html, include_comments=False, favor_precision=True)


async def article_text(html: str, *, lead: str) -> str:
    """The article's paragraphs, or `BodyUnavailable` when what came out is not an article: shorter than the
    lead already held, or too short to be one — an interstitial, a photo page, a consent banner."""
    text = await asyncio.to_thread(
        _extract, html
    )  # CPU and lxml, beside a loop that also serves REST
    text = (text or "").strip()
    if len(text) < max(len(lead.strip()), MIN_ARTICLE_CHARS):
        raise BodyUnavailable("the page holds no article text", final=True)
    return text[:MAX_TEXT_CHARS]
