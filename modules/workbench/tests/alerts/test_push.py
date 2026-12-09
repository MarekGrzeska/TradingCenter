"""Push as a second way to tell: the devices, the sender's wire (signed token, hosts, answers), and what a fire records
when Telegram and the phone disagree. Apple is a mock transport — no socket is opened."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta

import asyncpg
import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

from alerts import store
from alerts.config import Settings
from alerts.delivery import Deliverer
from alerts.gateway import Sent
from alerts.push import ALARM_SOUND, ApnsSender, Pushed, body_of, fire_link, payload_of, target_of

from .builders import FakePusher, condition, rule

T0 = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
TOKEN = "ab" * 32

_KEY = ec.generate_private_key(ec.SECP256R1())
PEM = _KEY.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
).decode()


def settings_with_apns(**overrides: str | None) -> Settings:
    values = {"apns_key": PEM, "apns_key_id": "KEY123", "apns_team_id": "TEAM123", "apns_topic": "app.example"}
    return Settings(
        database_url="postgresql://localhost:5432/test?sslmode=require", database_user="u", _env_file=None, **{**values, **overrides}
    )


def sender_over(handler) -> ApnsSender:
    return ApnsSender(settings_with_apns(), httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_push_is_off_unless_all_four_settings_are_there() -> None:
    assert settings_with_apns().pushing
    assert not settings_with_apns(apns_topic=None).pushing
    assert not settings_with_apns(apns_key="   ").pushing


def test_the_key_stays_out_of_the_settings_repr() -> None:
    assert "BEGIN PRIVATE KEY" not in repr(settings_with_apns())


def test_a_body_is_cut_to_150_characters_and_the_link_is_the_fire_while_the_place_is_kept_apart() -> None:
    assert len(body_of("x " * 300)) == 150
    assert fire_link(7) == "tradingcenter://alerts/fires/7"
    assert target_of({"symbol": "US100", "resolution": "M5"}, None) == "tradingcenter://chart/US100?interval=M5"
    assert target_of({"symbol": "US100"}, {"artifact_id": 3}) == "tradingcenter://artifacts/3"
    assert target_of(None, {"instruments": ["XAUUSD"]}) == "tradingcenter://chart/XAUUSD"
    assert target_of(None, {"channel": "Macro"}) is None


async def test_the_request_goes_to_the_devices_host_with_a_token_that_verifies() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200)

    sender = sender_over(handler)
    sandbox = await sender.send(device_token=TOKEN, environment="sandbox", title="T", body="B", link="tradingcenter://x")
    await sender.send(device_token=TOKEN, environment="production", title="T", body="B", link="tradingcenter://x")

    assert sandbox.ok
    assert [r.url.host for r in seen] == ["api.sandbox.push.apple.com", "api.push.apple.com"]
    assert seen[0].headers["apns-topic"] == "app.example"
    assert json.loads(seen[0].content)["link"] == "tradingcenter://x"
    head, claims, signature = seen[0].headers["authorization"].removeprefix("bearer ").split(".")
    pad = lambda part: base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
    assert json.loads(pad(head)) == {"alg": "ES256", "kid": "KEY123"}
    assert json.loads(pad(claims))["iss"] == "TEAM123"
    raw = pad(signature)
    der = utils.encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    _KEY.public_key().verify(der, f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))  # raises when wrong
    # One token serves both calls: Apple refuses a fresh one more often than every twenty minutes.
    assert seen[0].headers["authorization"] == seen[1].headers["authorization"]


@pytest.mark.parametrize(
    ("status", "reason", "expected"),
    [
        (410, "Unregistered", Pushed(ok=False, dead_token=True, reason="Unregistered")),
        (400, "BadDeviceToken", Pushed(ok=False, dead_token=True, reason="BadDeviceToken")),
        (429, "TooManyRequests", Pushed(ok=False, transient=True, reason="TooManyRequests")),
        (400, "PayloadTooLarge", Pushed(ok=False, reason="PayloadTooLarge")),
    ],
)
async def test_apples_answers_are_told_apart(status: int, reason: str, expected: Pushed) -> None:
    sender = sender_over(lambda _r: httpx.Response(status, json={"reason": reason}))

    assert await sender.send(device_token=TOKEN, environment="production", title="T", body="B", link="l") == expected


async def test_an_unanswered_request_is_transient() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=request)

    assert (await sender_over(down).send(device_token=TOKEN, environment="production", title="T", body="B", link="l")).transient


def test_an_alarm_push_goes_through_focus_and_names_its_fire_and_a_plain_one_is_as_before() -> None:
    plain = payload_of(title="T", body="B", link="l")
    alarm = payload_of(title="T", body="B", link="l", alarm_fire=42)

    assert plain == {"aps": {"alert": {"title": "T", "body": "B"}, "sound": "default"}, "link": "l"}
    assert alarm["aps"] == {
        "alert": {"title": "T", "body": "B"},
        "sound": ALARM_SOUND,
        "interruption-level": "time-sensitive",
        "mutable-content": 1,
    }
    assert (alarm["link"], alarm["alarm"]) == ("l", {"fire": 42})


async def pushing_fire(pool, *, at: datetime = T0, **overrides) -> int:
    async with pool.acquire() as conn:
        row = await store.insert_rule(
            conn, rule(condition(), cooldown_seconds=0, push_enabled=True, **overrides), created_by="operator", now=at
        )
        fire = await store.record_fire(conn, row["id"], edge_at=at, text="US100 in the demand zone", value=1.1, now=at)
    assert fire is not None
    return fire


async def push_of(db, fire: int) -> tuple[str | None, str | None, str]:
    row = await db.fetchrow("SELECT push_state, push_reason, state FROM fires WHERE id = $1", fire)
    return row["push_state"], row["push_reason"], row["state"]


async def register(pool, token: str = TOKEN) -> int:
    async with pool.acquire() as conn:
        return (await store.register_device(conn, token=token, environment="sandbox", app_version="1.0"))["id"]


@pytest.mark.db
async def test_registering_the_same_token_again_refreshes_one_device_and_switches_it_back_on(pool, db) -> None:
    first = await register(pool)
    async with pool.acquire() as conn:
        await store.disable_device(conn, first, "signed out in the app")
    async with pool.acquire() as conn:
        again = await store.register_device(conn, token=TOKEN, environment="production", app_version="1.1")

    assert again["id"] == first
    assert await db.fetchval("SELECT count(*) FROM devices") == 1
    row = await db.fetchrow("SELECT disabled_at, app_version, environment FROM devices")
    assert (row["disabled_at"], row["app_version"], row["environment"]) == (None, "1.1", "production")


@pytest.mark.db
async def test_a_fire_with_push_goes_to_the_device_even_when_telegram_refuses(pool, settings, door, db) -> None:
    await register(pool)
    fire = await pushing_fire(pool, name="US100 zone")
    door.answers = [Sent(ok=False, reason="the bot was blocked")]
    pusher = FakePusher()

    await Deliverer(pool, settings, door, pusher).run(T0)  # type: ignore[arg-type]

    assert await push_of(db, fire) == ("delivered", None, "refused")
    assert pusher.sent[0]["title"] == "US100 zone"
    assert pusher.sent[0]["link"] == f"tradingcenter://alerts/fires/{fire}"


@pytest.mark.db
async def test_a_rule_with_an_alarm_pushes_its_fire_as_an_alarm(pool, settings, door, db) -> None:
    await register(pool)
    fire = await pushing_fire(pool, alarm=True)
    pusher = FakePusher()

    await Deliverer(pool, settings, door, pusher).run(T0)  # type: ignore[arg-type]

    assert await push_of(db, fire) == ("delivered", None, "delivered")
    assert (pusher.sent[0]["alarm_fire"], pusher.sent[0]["link"]) == (fire, f"tradingcenter://alerts/fires/{fire}")


@pytest.mark.db
async def test_without_apns_the_fire_says_so_and_telegram_still_delivers(pool, settings, door, db) -> None:
    await register(pool)
    fire = await pushing_fire(pool)

    await Deliverer(pool, settings, door, None).run(T0)

    assert await push_of(db, fire) == ("undeliverable", "brak APNs", "delivered")


@pytest.mark.db
async def test_a_dead_token_switches_the_device_off_and_the_next_fire_skips_it(pool, settings, door, db) -> None:
    device = await register(pool)
    first = await pushing_fire(pool)
    pusher = FakePusher()
    pusher.answers = [Pushed(ok=False, dead_token=True, reason="Unregistered")]
    deliverer = Deliverer(pool, settings, door, pusher)  # type: ignore[arg-type]

    await deliverer.run(T0)
    second = await pushing_fire(pool, at=T0 + timedelta(minutes=1))
    await deliverer.run(T0 + timedelta(minutes=1))

    assert (await push_of(db, first))[0] == "failed"
    assert await db.fetchval("SELECT disabled_reason FROM devices WHERE id = $1", device) == "Unregistered"
    assert len(pusher.sent) == 1
    assert (await push_of(db, second))[:2] == ("undeliverable", "no device is registered")


@pytest.mark.db
async def test_a_transient_answer_retries_only_the_push(pool, settings, door, db) -> None:
    await register(pool)
    fire = await pushing_fire(pool)
    pusher = FakePusher()
    pusher.answers = [Pushed(ok=False, transient=True, reason="TooManyRequests")]
    deliverer = Deliverer(pool, settings, door, pusher)  # type: ignore[arg-type]

    await deliverer.run(T0)
    assert await push_of(db, fire) == ("pending", "TooManyRequests", "pending")
    await deliverer.run(T0 + timedelta(minutes=2))

    assert (await push_of(db, fire))[0] == "delivered"
    assert len(door.sent) == 1  # Telegram was not told twice
    assert len(pusher.sent) == 2


@pytest.mark.db
async def test_a_rule_without_push_never_touches_the_pusher(pool, settings, door, db) -> None:
    async with pool.acquire() as conn:
        row = await store.insert_rule(conn, rule(condition(), cooldown_seconds=0), created_by="operator", now=T0)
        await store.record_fire(conn, row["id"], edge_at=T0, text="x", value=1.0, now=T0)
    pusher = FakePusher()

    await Deliverer(pool, settings, door, pusher).run(T0)  # type: ignore[arg-type]

    assert pusher.sent == []
    assert await db.fetchval("SELECT push_state FROM fires") is None


@pytest.mark.db
async def test_the_device_routes_register_refresh_and_unregister(api, db) -> None:
    body = {"token": TOKEN, "environment": "sandbox", "app_version": "1.0"}
    created = await api.post("/devices", json=body)
    again = await api.post("/devices", json={**body, "app_version": "1.1"})

    assert created.status_code == 201 and again.json()["id"] == created.json()["id"]
    assert await db.fetchval("SELECT count(*) FROM devices WHERE disabled_at IS NULL") == 1

    assert (await api.delete(f"/devices/{created.json()['id']}")).status_code == 204
    assert await db.fetchval("SELECT count(*) FROM devices WHERE disabled_at IS NULL") == 0
    assert (await api.delete("/devices/9999")).status_code == 404


async def test_a_token_that_is_not_hex_is_refused(api) -> None:
    refused = await api.post("/devices", json={"token": "not-a-token" * 4, "environment": "sandbox", "app_version": "1"})

    assert refused.status_code == 422


async def push_only_fire(pool, *, at: datetime = T0, **overrides) -> tuple[int, int]:
    async with pool.acquire() as conn:
        row = await store.insert_rule(
            conn,
            rule(condition(), destination=None, cooldown_seconds=0, push_enabled=True, **overrides),
            created_by="operator",
            now=at,
        )
        fire = await store.record_fire(conn, row["id"], edge_at=at, text="US100 below 20000", value=1.1, now=at)
    assert fire is not None
    return row["id"], fire


@pytest.mark.db
async def test_a_push_only_rule_is_delivered_by_the_push_alone_and_a_one_time_one_switches_off(pool, settings, door, db) -> None:
    await register(pool)
    rule_id, fire = await push_only_fire(pool, mode="once")
    pusher = FakePusher()

    await Deliverer(pool, settings, door, pusher).run(T0)  # type: ignore[arg-type]

    assert await push_of(db, fire) == ("delivered", None, "delivered")
    assert door.sent == []
    assert await db.fetchval("SELECT enabled FROM rules WHERE id = $1", rule_id) is False


@pytest.mark.db
async def test_a_push_only_rule_without_apns_is_undeliverable_for_the_push_reason_even_without_a_door(pool, settings, db) -> None:
    await register(pool)
    _, fire = await push_only_fire(pool)

    await Deliverer(pool, settings, None, None).run(T0)

    row = await db.fetchrow("SELECT state, reason FROM fires WHERE id = $1", fire)
    assert (row["state"], row["reason"]) == ("undeliverable", "push: brak APNs")


@pytest.mark.db
async def test_a_push_only_rule_is_held_to_its_cap_and_the_notice_goes_by_push(pool, settings, door, db) -> None:
    await register(pool)
    rule_id, _ = await push_only_fire(pool, max_per_hour=2)
    async with pool.acquire() as conn:
        for minute in range(1, 4):
            at = T0 + timedelta(seconds=minute)
            await store.record_fire(conn, rule_id, edge_at=at, text=f"again {minute}", value=1.1, now=at)
    pusher = FakePusher()

    await Deliverer(pool, settings, door, pusher).run(T0 + timedelta(minutes=1))  # type: ignore[arg-type]

    states = [row["state"] for row in await db.fetch("SELECT state FROM fires WHERE rule_id = $1 ORDER BY id", rule_id)]
    assert states.count("delivered") == 2 and states.count("throttled") == 2
    assert len([sent for sent in pusher.sent if "zdławiona" in sent["body"]]) == 1
    assert door.sent == []


@pytest.mark.db
async def test_the_database_refuses_a_rule_that_tells_nobody(pool) -> None:
    async with pool.acquire() as conn:
        with pytest.raises(asyncpg.CheckViolationError):
            await store.insert_rule(conn, rule(condition(), destination=None), created_by="operator", now=T0)
