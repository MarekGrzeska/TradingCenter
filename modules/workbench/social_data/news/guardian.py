"""The Guardian's Open Platform: the whole article of an item the feed only introduced."""

from __future__ import annotations

from urllib.parse import urlsplit

import httpx

from .page import MAX_TEXT_CHARS, BodyUnavailable

# Fixed here, never taken from the feed: the item's link only supplies a path.
API_HOST = "https://content.guardianapis.com"
ARTICLE_HOST = "www.theguardian.com"

# App Service does not hand an empty value for a Key Vault reference it cannot resolve — it hands the reference
# itself, as text. Sent to the Guardian as a key, that would be a request with a secret's *name* in it.
_UNRESOLVED_PREFIX = "@Microsoft.KeyVault("


def key_problem(key: str | None) -> str | None:
    """Why there is no usable key, or `None` when there is one. The key itself is never part of the answer."""
    if key is None or not key.strip():
        return "no API key configured"
    if key.strip().startswith(_UNRESOLVED_PREFIX):
        return "API key is an unresolved Key Vault reference"
    return None


async def article_text(client: httpx.AsyncClient, key: str, guid: str | None) -> str:
    """`bodyText` of the article the feed's `guid` names. The key is a query parameter, so it is kept out of
    every message raised from here: a reason is stored and shown."""
    try:
        parts = urlsplit(guid or "")
    except ValueError:
        parts = urlsplit("")
    if parts.scheme != "https" or parts.hostname != ARTICLE_HOST or not parts.path.strip("/"):
        raise BodyUnavailable("link outside the source", final=True)
    try:
        response = await client.get(
            f"{API_HOST}{parts.path}",
            params={"show-fields": "bodyText", "api-key": key},
            follow_redirects=False,
        )
    except httpx.HTTPError as err:
        raise BodyUnavailable(type(err).__name__, final=False) from None
    if response.status_code in (401, 403):
        raise BodyUnavailable(f"API refused the key: HTTP {response.status_code}", final=False)
    if response.status_code == 404:
        raise BodyUnavailable("the API does not know the article", final=True)
    if not response.is_success:
        raise BodyUnavailable(f"API answered HTTP {response.status_code}", final=False)
    try:
        text = response.json()["response"]["content"]["fields"]["bodyText"]
    except (ValueError, KeyError, TypeError):
        raise BodyUnavailable("the API answer holds no article text", final=True) from None
    if not isinstance(text, str) or not text.strip():
        raise BodyUnavailable("the API answer holds no article text", final=True)
    return text.strip()[:MAX_TEXT_CHARS]
