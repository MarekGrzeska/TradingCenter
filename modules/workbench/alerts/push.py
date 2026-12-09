"""Apple Push Notification service, spoken to directly: a signed token and one HTTP/2 request per device.

No intermediary sees the alert text. The key never leaves this module — not into a log line, not into an answer."""

from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

from .config import Settings

HOSTS = {"production": "https://api.push.apple.com", "sandbox": "https://api.sandbox.push.apple.com"}
# Apple refuses a provider token older than an hour and a new one more often than every twenty minutes.
TOKEN_LIFETIME_SECONDS = 50 * 60
BODY_LIMIT = 150
# What Apple answers when the device will never be reachable again: the app is gone, or the token is for another build.
DEAD_TOKEN_REASONS = {"BadDeviceToken", "Unregistered", "DeviceTokenNotForTopic"}
NOT_CONFIGURED = "brak APNs"
# In the app's bundle and its notification extension (modules/ios/assets/sounds); AlarmKit loops the same file.
ALARM_SOUND = "marimba.caf"


@dataclass(frozen=True)
class Pushed:
    ok: bool
    transient: bool = False
    dead_token: bool = False
    reason: str | None = None


def body_of(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= BODY_LIMIT else flat[: BODY_LIMIT - 1].rstrip() + "…"


def fire_link(fire_id: int) -> str:
    """Where a tap on a fire's push goes: the fire itself in the app's archive, which carries the way to its place."""
    return f"tradingcenter://alerts/fires/{fire_id}"


def target_of(arguments: dict[str, Any] | None, attributes: dict[str, Any] | None) -> str | None:
    """The place an alert is about, as far as its rule or event says: the artifact a finished run left, else the chart of
    the instrument a value rule's tool names in its arguments, or an event in its attributes. Neither is certain."""
    arguments, attributes = arguments or {}, attributes or {}
    artifact = attributes.get("artifact_id")
    if isinstance(artifact, int) and not isinstance(artifact, bool):
        return f"tradingcenter://artifacts/{artifact}"
    instrument = arguments.get("symbol") or arguments.get("epic")
    if not instrument:
        named = attributes.get("instruments")
        instrument = named[0] if isinstance(named, list) and named else None
    if not isinstance(instrument, str) or not instrument:
        return None
    interval = arguments.get("resolution") or arguments.get("interval")
    query = f"?interval={quote(interval)}" if isinstance(interval, str) and interval else ""
    return f"tradingcenter://chart/{quote(instrument)}{query}"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


class ApnsSender:
    """Built only when the four settings are present. `client` is injectable so a test never opens a socket."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        assert settings.pushing
        self._key = serialization.load_pem_private_key(_pem(settings.apns_key or "").encode(), password=None)
        self._key_id = settings.apns_key_id or ""
        self._team = settings.apns_team_id or ""
        self._topic = settings.apns_topic or ""
        self._client = client or httpx.AsyncClient(http2=True, timeout=10.0)
        self._token: tuple[str, float] | None = None

    def _provider_token(self, now: float) -> str:
        if self._token is not None and now - self._token[1] < TOKEN_LIFETIME_SECONDS:
            return self._token[0]
        head = _b64(json.dumps({"alg": "ES256", "kid": self._key_id}, separators=(",", ":")).encode())
        claims = _b64(json.dumps({"iss": self._team, "iat": int(now)}, separators=(",", ":")).encode())
        signing_input = f"{head}.{claims}".encode()
        assert isinstance(self._key, ec.EllipticCurvePrivateKey)
        r, s = utils.decode_dss_signature(self._key.sign(signing_input, ec.ECDSA(hashes.SHA256())))
        token = f"{head}.{claims}.{_b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
        self._token = (token, now)
        return token

    async def send(
        self, *, device_token: str, environment: str, title: str, body: str, link: str, alarm_fire: int | None = None
    ) -> Pushed:
        """Never raises for what Apple answers — the answer is the result."""
        payload = payload_of(title=title, body=body, link=link, alarm_fire=alarm_fire)
        headers = {
            "authorization": f"bearer {self._provider_token(time.time())}",
            "apns-topic": self._topic,
            "apns-push-type": "alert",
            "apns-priority": "10",
        }
        try:
            response = await self._client.post(f"{HOSTS[environment]}/3/device/{device_token}", json=payload, headers=headers)
        except httpx.RequestError as err:
            return Pushed(ok=False, transient=True, reason=f"APNs did not answer: {type(err).__name__}")
        if response.status_code == 200:
            return Pushed(ok=True)
        reason = _reason(response)
        if response.status_code == 410 or reason in DEAD_TOKEN_REASONS:
            return Pushed(ok=False, dead_token=True, reason=reason)
        # 403 with an expired token is ours to renew; a rate limit or a server error is Apple's to recover from.
        if reason == "ExpiredProviderToken":
            self._token = None
        return Pushed(ok=False, transient=response.status_code in (429, 500, 503) or reason == "ExpiredProviderToken", reason=reason)

    async def aclose(self) -> None:
        await self._client.aclose()


def payload_of(*, title: str, body: str, link: str, alarm_fire: int | None = None) -> dict[str, object]:
    """An alarm's push goes through Focus and lets the phone's extension turn it into an AlarmKit alarm, one per fire."""
    alert = {"title": title, "body": body}
    if alarm_fire is None:
        return {"aps": {"alert": alert, "sound": "default"}, "link": link}
    aps = {"alert": alert, "sound": ALARM_SOUND, "interruption-level": "time-sensitive", "mutable-content": 1}
    return {"aps": aps, "link": link, "alarm": {"fire": alarm_fire}}


def _pem(raw: str) -> str:
    """A key kept in one environment line has its newlines written as `\\n`."""
    return raw.replace("\\n", "\n")


def _reason(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    return str(body.get("reason") or f"HTTP {response.status_code}") if isinstance(body, dict) else f"HTTP {response.status_code}"
