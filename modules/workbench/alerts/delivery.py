"""From a rule going off to a message on the phone — and what is done when it does not arrive.

The door keeps no memory and no queue, so everything about a message that has not arrived is kept here: the fire is written
before the door is asked, it is tried again while a retry still makes sense, and it is let go when it does not. Delivery is at
least once: a crash between Telegram taking a message and this recording it tells the operator twice, which is the cheaper
side of a choice the other side of which is a lost alert."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

import asyncpg

from . import store, template
from .automations import ABSENT, Automations, AutomationsUnreachable
from .config import Settings
from .gateway import Gateway, Sent
from .push import NOT_CONFIGURED, ApnsSender, body_of, link_of

log = logging.getLogger(__name__)

# How many fires one tick takes, and how long a claimed one is left alone before another tick may take it.
BATCH = 20
LEASE_SECONDS = 60
# Where a retry of a fire the door had no answer for starts, doubling to a ceiling.
FIRST_RETRY_SECONDS = 30
LONGEST_RETRY_SECONDS = 900
NO_DOOR = "there is no door to Telegram in this process"
SETTLED_PUSH = ("delivered", "failed", "undeliverable")


@dataclass(frozen=True)
class PushOutcome:
    """What became of a fire's push: `wait` is why it must be asked again (Apple asked to wait), otherwise `state` is final —
    or `None` for a rule without push."""

    wait: str | None = None
    state: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class StartOutcome:
    """What became of the run a fire asks for: `wait` when the package did not answer, otherwise `state` (`started` or
    `refused`, both final) — or `None` for a rule that starts nothing."""

    wait: str | None = None
    state: str | None = None
    reason: str | None = None


class Deliverer:
    def __init__(
        self,
        pool: asyncpg.Pool,
        settings: Settings,
        gateway: Gateway | None,
        pusher: ApnsSender | None = None,
        automations: Automations | None = None,
    ) -> None:
        self._pool = pool
        self._settings = settings
        self._gateway = gateway
        self._pusher = pusher
        self._automations = automations

    @property
    def delivering(self) -> bool:
        return self._gateway is not None

    async def run(self, now: datetime) -> int:
        """The fires that are due, sent. Returns how many were taken."""
        async with self._pool.acquire() as conn:
            due = await store.claim_deliveries(conn, now=now, limit=BATCH, lease_seconds=LEASE_SECONDS)
        for row in due:
            try:
                await self._deliver(row, now)
            except Exception:
                # Left leased: it is tried again when the lease runs out, and the log says why it was not this time.
                log.exception("fire %s could not be delivered", row["id"])
        return len(due)

    async def _deliver(self, row: asyncpg.Record, now: datetime) -> None:
        window = timedelta(hours=self._settings.retry_window_hours)
        if now - row["created_at"] > window:
            await self._give_up(row, "abandoned", f"not delivered within {self._settings.retry_window_hours} h, and too late to be news")
            return
        if not row["enabled"]:
            await self._give_up(row, "abandoned", "the rule was switched off before this was sent")
            return
        telegram = row["destination"] is not None
        # The throttle sits before the run and the push as well as the message: one ceiling per rule, however it tells.
        if (self._gateway is not None or not telegram) and row["parts_sent"] == 0 and await self._throttled(row, now):
            return
        started = await self._start(row)
        pushed = await self._push(row, now)
        push_wait = pushed.wait or started.wait
        if not telegram:
            await self._settle_without_telegram(row, now, pushed, started)
            return
        if self._gateway is None:
            if push_wait:
                await self._retry(row, now, push_wait)
            else:
                await self._give_up(row, "undeliverable", NO_DOOR)
            return

        # Ok for a fire whose every part arrived before a crash kept it from being settled.
        sent = Sent(ok=True)
        for part in template.parts(row["text"])[row["parts_sent"] :]:
            sent = await self._gateway.send(row["destination"], row["bot"], part)
            if not sent.ok:
                break
            async with self._pool.acquire() as conn:
                await store.part_sent(conn, row["id"])
        async with self._pool.acquire() as conn, conn.transaction():
            if sent.ok and push_wait:
                # Every part is on the phone, so the retry sends none of them again and only the push is asked once more.
                await store.retry_fire(conn, row["id"], at=now + timedelta(seconds=FIRST_RETRY_SECONDS), reason=push_wait)
            elif sent.ok:
                await store.settle_fire(conn, row["id"], state="delivered", now=now)
                if row["mode"] == "once":
                    await store.finish_once_rule(conn, row["rule_id"], "fired")
            elif sent.transient:
                wait = sent.retry_after_seconds or min(FIRST_RETRY_SECONDS * 2 ** (row["attempts"] - 1), LONGEST_RETRY_SECONDS)
                await store.retry_fire(conn, row["id"], at=now + timedelta(seconds=wait), reason=sent.reason or "the door asked to wait")
            else:
                await store.settle_fire(conn, row["id"], state="refused", reason=sent.reason)
                await store.reopen_once_rule(conn, row["rule_id"])

    async def _settle_without_telegram(
        self, row: asyncpg.Record, now: datetime, pushed: PushOutcome, started: StartOutcome
    ) -> None:
        """A rule with no Telegram recipient: the fire is what became of its push and its run — told if either landed."""
        wait = pushed.wait or started.wait
        if wait is not None:
            await self._retry(row, now, wait)
            return
        async with self._pool.acquire() as conn, conn.transaction():
            if pushed.state == "delivered" or started.state == "started":
                await store.settle_fire(conn, row["id"], state="delivered", now=now)
                if row["mode"] == "once":
                    await store.finish_once_rule(conn, row["rule_id"], "fired")
                return
            reasons = []
            if pushed.state is not None:
                reasons.append(f"push: {pushed.reason or pushed.state}")
            if started.state is not None:
                reasons.append(f"automation: {started.reason or started.state}")
            alone = pushed.state is None and started.state == "refused"
            await store.settle_fire(conn, row["id"], state="refused" if alone else "undeliverable", reason="; ".join(reasons))
            await store.reopen_once_rule(conn, row["rule_id"])

    async def _start(self, row: asyncpg.Record) -> StartOutcome:
        """Asks for the fire's run, once it has an answer never again: the key is the fire's, so a retry after a lost
        answer finds the run it made rather than making a second."""
        if row["automation"] is None:
            return StartOutcome()
        if row["automation_state"] in ("started", "refused"):
            return StartOutcome(state=row["automation_state"], reason=row["automation_reason"])
        if self._automations is None:
            return await self._settle_start(row, "refused", reason=ABSENT)
        given = store.json_of(row["automation_input"]) or {}
        try:
            started = await self._automations.start(row["automation"], given, fire_id=row["id"])
        except AutomationsUnreachable as err:
            return StartOutcome(wait=str(err))
        if started.run_id is not None:
            return await self._settle_start(row, "started", run_id=started.run_id)
        return await self._settle_start(row, "refused", reason=started.refusal)

    async def _settle_start(
        self, row: asyncpg.Record, state: str, *, run_id: int | None = None, reason: str | None = None
    ) -> StartOutcome:
        async with self._pool.acquire() as conn:
            await store.settle_automation(conn, row["id"], state=state, run_id=run_id, reason=reason)
        return StartOutcome(state=state, reason=reason)

    async def _retry(self, row: asyncpg.Record, now: datetime, reason: str) -> None:
        wait = min(FIRST_RETRY_SECONDS * 2 ** (row["attempts"] - 1), LONGEST_RETRY_SECONDS)
        async with self._pool.acquire() as conn:
            await store.retry_fire(conn, row["id"], at=now + timedelta(seconds=wait), reason=reason)

    async def _push(self, row: asyncpg.Record, now: datetime) -> PushOutcome:
        """Tells every active device, once. A device Apple calls dead is switched off, and no device is no failure."""
        if not row["push_enabled"]:
            return PushOutcome()
        if row["push_state"] in SETTLED_PUSH:
            return PushOutcome(state=row["push_state"], reason=row["push_reason"])
        if self._pusher is None:
            return await self._settle_push(row, "undeliverable", NOT_CONFIGURED)
        instrument, interval = _subject(row)
        link = link_of(instrument=instrument, interval=interval, fire_id=row["id"], artifact_id=_artifact(row))
        alarm_fire = row["id"] if row["alarm"] else None
        landed, wait, last = await self._to_devices(title=row["rule_name"], body=body_of(row["text"]), link=link, alarm_fire=alarm_fire)
        if landed is None:
            return await self._settle_push(row, "undeliverable", "no device is registered")
        if wait is not None and landed == 0:
            async with self._pool.acquire() as conn:
                await store.settle_push(conn, row["id"], state="pending", reason=wait)
            return PushOutcome(wait=wait)
        if landed:
            return await self._settle_push(row, "delivered", None)
        return await self._settle_push(row, "failed", last or "every device was refused")

    async def _to_devices(
        self, *, title: str, body: str, link: str, alarm_fire: int | None = None
    ) -> tuple[int | None, str | None, str | None]:
        assert self._pusher is not None
        return await to_devices(self._pool, self._pusher, title=title, body=body, link=link, alarm_fire=alarm_fire)

    async def _settle_push(self, row: asyncpg.Record, state: str, reason: str | None) -> PushOutcome:
        async with self._pool.acquire() as conn:
            await store.settle_push(conn, row["id"], state=state, reason=reason)
        return PushOutcome(state=state, reason=reason)

    async def _give_up(self, row: asyncpg.Record, state: str, reason: str) -> None:
        if row["push_enabled"] and row["push_state"] in (None, "pending"):
            await self._settle_push(row, "failed", reason)
        if row["automation"] is not None and row["automation_state"] is None:
            await self._settle_start(row, "refused", reason=reason)
        async with self._pool.acquire() as conn, conn.transaction():
            await store.settle_fire(conn, row["id"], state=state, reason=reason)
            await store.reopen_once_rule(conn, row["rule_id"])

    async def _throttled(self, row: asyncpg.Record, now: datetime) -> bool:
        """Whether this rule has already told as much as it may this hour. If so the fire is let go, and the operator is
        told once — not once per fire, which would be the flood the cap is there to stop."""
        cap = row["max_per_hour"] or self._settings.max_per_hour
        hour_ago = now - timedelta(hours=1)
        async with self._pool.acquire() as conn:
            told = await store.delivered_since(conn, row["rule_id"], hour_ago)
        if told < cap:
            return False

        async with self._pool.acquire() as conn, conn.transaction():
            await store.settle_fire(conn, row["id"], state="throttled", reason=f"the rule has already told {cap} times in the last hour")
            skipped = await store.throttled_since(conn, row["rule_id"], hour_ago)
        by_push = row["destination"] is None
        if by_push and not row["push_enabled"]:
            # A rule that only starts an automation has nobody to tell that it is throttled; the history says it.
            return True
        if (self._pusher if by_push else self._gateway) is None:
            return True
        async with self._pool.acquire() as conn:
            mine = await store.claim_throttle_notice(conn, row["rule_id"], now=now, since=hour_ago)
        if mine:
            notice = (
                f"Reguła „{row['rule_name']}” jest zdławiona: wysłała już {cap} wiadomości w ciągu godziny, "
                f"więc kolejne odpalenia są pomijane (do tej pory: {skipped}). Nic z tego nie zostanie wysłane później."
            )
            if by_push:
                link = link_of(instrument=None, interval=None, fire_id=row["id"])
                landed, _, _ = await self._to_devices(title=row["rule_name"], body=body_of(notice), link=link)
                told = bool(landed)
            else:
                assert self._gateway is not None
                told = (await self._gateway.send(row["destination"], row["bot"], notice)).ok
            if not told:
                async with self._pool.acquire() as conn:
                    await store.release_throttle_notice(conn, row["rule_id"])
        return True


def _subject(row: asyncpg.Record) -> tuple[str | None, str | None]:
    """The instrument and interval an alert is about, as far as its rule or event says: a value rule names them in the
    arguments of its tool, an event in its attributes. Neither is certain, and a push without them opens Signals."""
    arguments = store.json_of(row["rule_arguments"]) or {}
    attributes = store.json_of(row["event_attributes"]) or {}
    instrument = arguments.get("symbol") or arguments.get("epic")
    if not instrument:
        named = attributes.get("instruments")
        instrument = named[0] if isinstance(named, list) and named else None
    interval = arguments.get("resolution") or arguments.get("interval")
    return (instrument if isinstance(instrument, str) else None, interval if isinstance(interval, str) else None)


def _artifact(row: asyncpg.Record) -> int | None:
    """The artifact an event says it is about — a finished run's — which is what the operator opens it to read."""
    attributes = store.json_of(row["event_attributes"]) or {}
    found = attributes.get("artifact_id")
    return found if isinstance(found, int) and not isinstance(found, bool) else None


async def to_devices(
    pool: asyncpg.Pool, pusher: ApnsSender, *, title: str, body: str, link: str, alarm_fire: int | None = None
) -> tuple[int | None, str | None, str | None]:
    """How many devices took it (`None`: there was none to ask), why Apple asked to wait, and the last refusal. A token
    Apple calls dead is switched off on the way."""
    async with pool.acquire() as conn:
        devices = await store.active_devices(conn)
    if not devices:
        return None, None, None
    landed, wait, last = 0, None, None
    for device in devices:
        pushed = await pusher.send(
            device_token=device["token"], environment=device["environment"], title=title, body=body, link=link,
            alarm_fire=alarm_fire,
        )
        if pushed.ok:
            landed += 1
        elif pushed.dead_token:
            async with pool.acquire() as conn:
                await store.disable_device(conn, device["id"], pushed.reason or "APNs refused the token")
        elif pushed.transient:
            wait = pushed.reason or "APNs asked to wait"
        else:
            last = pushed.reason
    return landed, wait, last
