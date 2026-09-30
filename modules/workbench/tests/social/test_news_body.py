"""Fetching the whole article: which addresses are asked at all, what is taken from the answer, and that a key
never leaves the Guardian's request. Pure logic and a scripted transport; the stored state is `test_news_store`."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from social_data.news import guardian, page, store
from social_data.news.body_loop import HOST_SPACING_SECONDS, BodyLoop
from social_data.news.sources import GuardianApi, NewsSource, Page

from .builders import NOON, feed_item

PAGES = Path(__file__).parent / "fixtures" / "pages"
HOSTS = ("www.example.com",)
ARTICLE = (PAGES / "article.html").read_text()


def client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    "url",
    [
        "http://www.example.com/a",
        "https://evil.example/a",
        "https://www.example.com.evil.example/a",
        "https://www.example.com:8443/a",
        "https://user:pw@www.example.com/a",
        "https://user@www.example.com/a",
        None,
        "",
    ],
)
def test_an_address_outside_the_declared_source_is_refused_before_any_request(url):
    with pytest.raises(page.BodyUnavailable) as refused:
        page.checked(url, HOSTS)

    assert refused.value.final


async def test_a_redirect_off_the_source_is_not_followed():
    asked = []

    def handler(request):
        asked.append(str(request.url))
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest"})

    with pytest.raises(page.BodyUnavailable, match="outside the source"):
        await page.fetch_html(client(handler), "https://www.example.com/a", HOSTS)

    assert asked == ["https://www.example.com/a"]


async def test_one_redirect_within_the_source_is_followed_and_a_second_is_not():
    def handler(request):
        if request.url.path == "/a":
            return httpx.Response(301, headers={"Location": "/b"})
        if request.url.path == "/b":
            return httpx.Response(301, headers={"Location": "/c"})
        return httpx.Response(200, text="<p>x</p>")

    with pytest.raises(page.BodyUnavailable, match="redirects"):
        await page.fetch_html(client(handler), "https://www.example.com/a", HOSTS)
    ok = await page.fetch_html(client(handler), "https://www.example.com/b", HOSTS)
    assert ok == "<p>x</p>"


async def test_a_page_beyond_two_megabytes_is_refused_and_a_5xx_is_worth_another_try():
    big = httpx.Response(200, content=b"x" * (page.MAX_PAGE_BYTES + 1))
    with pytest.raises(page.BodyUnavailable, match="2 MB"):
        await page.fetch_html(client(lambda r: big), "https://www.example.com/a", HOSTS)

    with pytest.raises(page.BodyUnavailable) as down:
        await page.fetch_html(
            client(lambda r: httpx.Response(503)), "https://www.example.com/a", HOSTS
        )
    assert not down.value.final


async def test_an_article_page_gives_its_paragraphs():
    text = await page.article_text(ARTICLE, lead="Iran says talks resume.")

    assert text.count("\n") >= 3 and "Strait of Hormuz" in text and "Copyright" not in text


@pytest.mark.parametrize("name", ["interstitial.html", "photo.html"])
async def test_what_is_not_an_article_never_replaces_the_lead(name):
    with pytest.raises(page.BodyUnavailable):
        await page.article_text((PAGES / name).read_text(), lead="")


async def test_an_extract_shorter_than_the_lead_is_refused():
    with pytest.raises(page.BodyUnavailable):
        await page.article_text(ARTICLE, lead="x" * 5000)


GUID = "https://www.theguardian.com/world/2026/sep/30/iran-talks"


def guardian_answer(text="Whole article.\n\nSecond paragraph."):
    return httpx.Response(200, json={"response": {"content": {"fields": {"bodyText": text}}}})


async def test_the_guardian_is_asked_at_its_own_host_for_the_path_of_the_guid():
    seen = []

    def handler(request):
        seen.append(request)
        return guardian_answer()

    text = await guardian.article_text(client(handler), "k3y", GUID)

    [request] = seen
    assert text.startswith("Whole article")
    assert request.url.host == "content.guardianapis.com"
    assert request.url.path == "/world/2026/sep/30/iran-talks"
    assert request.url.params["show-fields"] == "bodyText"


async def test_a_guid_off_the_guardian_is_not_asked_and_a_failure_never_says_the_key():
    with pytest.raises(page.BodyUnavailable, match="outside"):
        await guardian.article_text(
            client(lambda r: guardian_answer()), "k3y", "https://evil.example/x"
        )

    def boom(request):
        raise httpx.ConnectError("no route to " + str(request.url))

    with pytest.raises(page.BodyUnavailable) as failed:
        await guardian.article_text(client(boom), "k3y", GUID)
    assert "k3y" not in failed.value.reason
    with pytest.raises(page.BodyUnavailable) as refused:
        await guardian.article_text(client(lambda r: httpx.Response(403)), "k3y", GUID)
    assert "k3y" not in refused.value.reason


@pytest.mark.parametrize(
    ("key", "problem"),
    [
        (None, "no API key"),
        ("  ", "no API key"),
        (
            "@Microsoft.KeyVault(SecretUri=https://kv.vault.azure.net/secrets/guardian-api-key/)",
            "unresolved",
        ),
        ("real-key", None),
    ],
)
def test_a_missing_key_and_an_unresolved_reference_are_both_no_key(key, problem):
    found = guardian.key_problem(key)

    assert (found is None) if problem is None else (problem in found)
    assert found is None or "Microsoft" not in found


# --- the loop, against a real database ------------------------------------------------------------------

PAGE_SOURCE = NewsSource("page-src", "P", "https://x/rss", body=Page(HOSTS))
API_SOURCE = NewsSource("api-src", "G", "https://x/rss", body=GuardianApi())


def body_loop(pool, handler, *, key="k", sleeps=None):
    async def sleep(seconds):
        if sleeps is not None:
            sleeps.append(seconds)

    return BodyLoop(
        pool,
        client(handler),
        [PAGE_SOURCE, API_SOURCE],
        tick_seconds=30,
        guardian_key=key,
        clock=lambda: NOON,
        sleep=sleep,
    )


async def stored(pool, source, *ids, url_host="www.example.com"):
    async with pool.acquire() as conn:
        await store.declare_sources(conn, [source])
        await store.insert_items(
            conn,
            source,
            [feed_item(i, url=f"https://{url_host}/{i}", summary="lead") for i in ids],
            seen_at=NOON,
            previous_fetch_at=None,
        )


async def states(pool):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT external_id, body_status, body_source, body_reason, body_attempts, length(content) AS n"
            " FROM news_items ORDER BY external_id"
        )
    return {r["external_id"]: dict(r) for r in rows}


@pytest.mark.db
async def test_a_pass_fills_what_it_can_spaces_one_host_and_a_failure_does_not_stop_it(pool):
    def handler(request):
        if request.url.path == "/bad":
            return httpx.Response(503)
        return httpx.Response(200, text=ARTICLE)

    sleeps: list[float] = []
    await stored(pool, "page-src", "good", "bad")

    await body_loop(pool, handler, sleeps=sleeps).tick()

    found = await states(pool)
    assert found["good"]["body_status"] == "fetched" and found["good"]["body_source"] == "page"
    assert found["good"]["n"] > 400
    assert found["bad"]["body_status"] == "pending" and found["bad"]["body_attempts"] == 1
    assert sleeps == [HOST_SPACING_SECONDS]


@pytest.mark.db
async def test_a_link_off_the_source_settles_without_a_request(pool):
    asked = []

    def handler(request):
        asked.append(request)
        return httpx.Response(200, text=ARTICLE)

    await stored(pool, "page-src", "a", url_host="evil.example")

    await body_loop(pool, handler).tick()

    found = await states(pool)
    assert (found["a"]["body_status"], found["a"]["body_reason"]) == (
        "failed",
        "link outside the source",
    )
    assert asked == []


@pytest.mark.db
async def test_the_guardian_is_filled_through_the_api_and_left_alone_without_a_key(pool):
    await stored(pool, "api-src", GUID)
    handler = lambda request: guardian_answer()

    await body_loop(pool, handler, key=None).tick()
    assert (await states(pool))[GUID]["body_status"] == "pending"

    await body_loop(pool, handler).tick()
    found = (await states(pool))[GUID]
    assert (found["body_status"], found["body_source"]) == ("fetched", "api")
