"""The loop that fills in the whole article of headlines already stored — apart from the collector, so a slow
page costs the reading of one headline and never the fetching of a feed.

A headline that cannot be filled is that headline's state. Only a pass that raised is a pass that did not happen."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx
from tc_runtime.liveness import LoopHeartbeat

from . import body, guardian, page, store
from .models import BodyJob
from .sources import GuardianApi, NewsSource, Page

log = logging.getLogger(__name__)

PER_PASS = 6
PER_SOURCE = 2
# Between two requests to one host: a reader with a tab open asks less often than this loop would otherwise.
HOST_SPACING_SECONDS = 5.0


def _now() -> datetime:
    return datetime.now(UTC)


class BodyLoop:
    def __init__(
        self,
        pool,
        client: httpx.AsyncClient,
        sources: Sequence[NewsSource],
        *,
        tick_seconds: int,
        guardian_key: str | None = None,
        clock: Callable[[], datetime] = _now,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        heartbeat: LoopHeartbeat | None = None,
    ) -> None:
        self._pool = pool
        self._client = client
        self._sources = {source.id: source for source in sources if source.enabled}
        self._tick = tick_seconds
        self._key = guardian_key
        self._api_problem = guardian.key_problem(guardian_key)
        self._clock = clock
        self._sleep = sleep
        self._heartbeat = heartbeat
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="news-body")

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    async def _run(self) -> None:
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("a news body pass failed")
            else:
                if self._heartbeat is not None:
                    self._heartbeat.beat()
            await asyncio.sleep(self._tick)

    async def close(self) -> None:
        await self._client.aclose()

    def _fetchable(self) -> list[str]:
        return [
            source_id
            for source_id, source in self._sources.items()
            if isinstance(source.body, Page)
            or (isinstance(source.body, GuardianApi) and self._api_problem is None)
        ]

    async def tick(self) -> None:
        async with self._pool.acquire() as conn:
            jobs = await store.due_for_body(
                conn,
                sources=self._fetchable(),
                now=self._clock(),
                limit=PER_PASS,
                per_source=PER_SOURCE,
            )
        last_host: str | None = None
        for job in jobs:
            host = self._host_of(job)
            if host is not None and host == last_host:
                await self._sleep(HOST_SPACING_SECONDS)
            last_host = host
            await self.fill(job)

    def _host_of(self, job: BodyJob) -> str | None:
        source = self._sources[job.source]
        return guardian.API_HOST if isinstance(source.body, GuardianApi) else _host(job.url)

    async def fill(self, job: BodyJob) -> None:
        source = self._sources[job.source]
        try:
            text, origin = await self._article(source, job)
        except page.BodyUnavailable as err:
            await self._failed(job, err)
            return
        except Exception as err:
            # Not this headline's fault to be given up on for good: the pass goes on, the headline is tried again.
            log.exception("news body for %s/%s raised", job.source, job.external_id)
            await self._failed(job, page.BodyUnavailable(type(err).__name__, final=False))
            return
        async with self._pool.acquire() as conn:
            await store.record_body(conn, job.source, job.external_id, text=text, origin=origin)

    async def _article(self, source: NewsSource, job: BodyJob) -> tuple[str, str]:
        match source.body:
            case GuardianApi():
                assert self._key is not None
                return await guardian.article_text(self._client, self._key, job.external_id), "api"
            case Page(hosts):
                html = await page.fetch_html(self._client, job.url, hosts)
                return await page.article_text(html, lead=job.summary), "page"
        raise page.BodyUnavailable("no way to the full text for this source", final=True)

    async def _failed(self, job: BodyJob, err: page.BodyUnavailable) -> None:
        log.warning("news body for %s/%s: %s", job.source, job.external_id, err.reason)
        now = self._clock()
        final, retry_at = body.failure_after(job.attempts + 1, now)
        async with self._pool.acquire() as conn:
            await store.record_body_failure(
                conn,
                job.source,
                job.external_id,
                reason=err.reason,
                final=final or err.final,
                retry_at=None if final or err.final else retry_at,
            )


def _host(url: str | None) -> str | None:
    try:
        return urlsplit(url or "").hostname
    except ValueError:
        return None
