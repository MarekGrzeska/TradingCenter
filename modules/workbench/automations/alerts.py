"""Telling the alerts package that a run has finished.

A run that ends is news to whoever set up a rule for it: a schedule that failed in the night, an analysis that left an
artifact to read. This package does not decide who is told. It hands over the run, with what a rule can filter by, and
the operator's rules in `/alerts` do the rest.

Done by a sweep rather than at the moment a run closes, as the other producers do it: a process stopped between a run
closing and the alerts package answering must still tell it, and a marker in the run's own row is the only thing that
survives that.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import asyncpg
import httpx

log = logging.getLogger(__name__)

EVENT_TYPE = "automations.run.finished"
EVENT_DESCRIPTION = "An automation's run reached its end, whichever way it ended"
EVENT_SCHEMA = {
    "type": "object",
    "description": "`text` is the ready message: the automation, how the run ended and why, and the artifact it left.",
    "properties": {
        "automation": {"type": "string", "x-seen-values": True},
        "run_id": {"type": "integer"},
        "status": {"type": "string", "enum": ["completed", "failed", "cancelled", "expired"]},
        "reason": {"type": "string"},
        "started_by": {"type": "string", "enum": ["operator", "schedule", "alert"]},
        "artifact_id": {"type": "integer"},
        "artifact_title": {"type": "string"},
    },
}

# How many runs one sweep tells, how often it looks, and how long a run stays worth telling.
BATCH = 20
SWEEP_SECONDS = 15.0
WINDOW = timedelta(hours=6)
# How long a run the alerts package refused is passed over, so a refused one cannot hold up every run behind it.
SULK = timedelta(minutes=10)

_WORDS = {"completed": "zakończony", "failed": "nieudany", "cancelled": "anulowany", "expired": "przeterminowany"}
_FROM = {"schedule": "z harmonogramu", "alert": "z reguły alertu", "operator": "ręcznie"}

# The artifact a run left is the newest one it saved: a run that wrote three meant the last to be read.
_UNTOLD = """
    SELECT r.id, r.automation_name, r.status, r.reason, r.source, a.id AS artifact_id, a.title AS artifact_title
      FROM runs r
      LEFT JOIN LATERAL (
          SELECT id, title FROM artifacts WHERE run_id = r.id ORDER BY id DESC LIMIT 1
      ) a ON true
     WHERE r.announced_at IS NULL AND r.status IN ('completed', 'failed', 'cancelled', 'expired') AND r.finished_at >= $1
     ORDER BY r.finished_at
     LIMIT $2
"""


class Rejected(Exception):
    """The alerts package answered, and the answer was no."""


class Unreachable(Exception):
    """The alerts package did not answer at all."""


class Publisher:
    """The two routes this package calls on the alerts package. The client is the host's, over the package's application in
    this process."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def announce(self) -> None:
        await self._send("put", f"/event-types/{EVENT_TYPE}", {"description": EVENT_DESCRIPTION, "schema": EVENT_SCHEMA})

    async def publish(self, *, source_key: str, attributes: dict[str, Any], text: str) -> None:
        await self._send("post", "/events", {"type": EVENT_TYPE, "source_key": source_key, "attributes": attributes, "text": text})

    async def _send(self, verb: str, path: str, body: dict[str, Any]) -> None:
        try:
            response = await getattr(self._client, verb)(path, json=body)
        except httpx.RequestError as err:
            raise Unreachable(f"the alerts package did not answer: {err}") from err
        if response.is_error:
            raise Rejected(f"the alerts package refused {path}: {_detail(response)}")


def _detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text.strip() or response.reason_phrase
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict):
        return str(detail.get("detail") or detail)
    return str(detail or body)


def artifact_link(artifact_id: int) -> str:
    """The address the iPhone app opens; the alerts package puts it in a push's payload from the event's attributes."""
    return f"tradingcenter://artifacts/{artifact_id}"


def message(row: asyncpg.Record, terminal_url: str) -> str:
    lines = [f"Automatyzacja „{row['automation_name']}” — bieg {_WORDS[row['status']]} ({_FROM[row['source']]})."]
    if row["reason"] and row["status"] != "completed":
        lines.append(" ".join(str(row["reason"]).split())[:400])
    if row["artifact_id"] is not None:
        lines += ["", f"Artefakt: {row['artifact_title']}", artifact_link(row["artifact_id"])]
        if terminal_url:
            lines.append(f"{terminal_url.rstrip('/')}/artifacts?id={row['artifact_id']}")
    return "\n".join(lines)


def attributes_of(row: asyncpg.Record) -> dict[str, Any]:
    attributes: dict[str, Any] = {
        "automation": row["automation_name"],
        "run_id": row["id"],
        "status": row["status"],
        "reason": row["reason"] or "",
        "started_by": row["source"],
    }
    if row["artifact_id"] is not None:
        attributes["artifact_id"] = row["artifact_id"]
        attributes["artifact_title"] = row["artifact_title"]
    return attributes


class RunAnnouncer:
    def __init__(self, pool: asyncpg.Pool, publisher: Publisher, terminal_url: str) -> None:
        self._pool = pool
        self._publisher = publisher
        self._terminal_url = terminal_url
        self._announced = False
        self._task: asyncio.Task[None] | None = None
        self._sulking: dict[int, datetime] = {}

    async def start(self) -> None:
        self._task = asyncio.create_task(self._loop(), name="automations-run-announcer")

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    async def _loop(self) -> None:
        while True:
            try:
                await self.run(datetime.now(UTC))
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("the run announcer could not finish a sweep")
            await asyncio.sleep(SWEEP_SECONDS)

    async def run(self, now: datetime) -> int:
        """How many finished runs were handed over. A failure costs that run its turn and nothing permanent."""
        if not self._announced:
            try:
                await self._publisher.announce()
                self._announced = True
            except (Rejected, Unreachable) as err:
                log.info("could not announce %s yet: %s", EVENT_TYPE, err)
                return 0
        self._sulking = {run: until for run, until in self._sulking.items() if until > now}
        async with self._pool.acquire() as conn:
            fetched = await conn.fetch(_UNTOLD, now - WINDOW, BATCH + len(self._sulking))
        handed = 0
        for row in [row for row in fetched if row["id"] not in self._sulking][:BATCH]:
            try:
                await self._publisher.publish(
                    source_key=str(row["id"]), attributes=attributes_of(row), text=message(row, self._terminal_url)
                )
            except (Rejected, Unreachable) as err:
                log.warning("could not hand over run %s: %s", row["id"], err)
                if isinstance(err, Rejected):
                    self._sulking[row["id"]] = now + SULK
                continue
            async with self._pool.acquire() as conn:
                await conn.execute("UPDATE runs SET announced_at = $2 WHERE id = $1", row["id"], now)
            handed += 1
        return handed


def build(pool: asyncpg.Pool, alerts: httpx.AsyncClient | None, terminal_url: str) -> RunAnnouncer | None:
    """`None` where there is no alerts package: runs finish and nobody is told."""
    if alerts is None:
        log.info("no alerts package — finished runs will not be announced")
        return None
    return RunAnnouncer(pool, Publisher(alerts), terminal_url)
