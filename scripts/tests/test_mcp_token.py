"""operator-mcp-access — the helper Claude Code runs for a token: which API each registered server asks for, and that it
refuses rather than waits when nobody is signed in. The token itself is MSAL's and Entra's."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

import mcp_token

INSTALLER = Path(__file__).resolve().parents[1] / "claude-mcp.sh"


def test_only_the_two_trading_mcps_are_registered_for_the_gateways_api(tmp_path: Path) -> None:
    calls = tmp_path / "calls"
    for tool in ("claude", "uv"):
        (tmp_path / tool).write_text(f'#!/bin/sh\necho "$@" >> {calls}\n')
        (tmp_path / tool).chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    subprocess.run(["bash", str(INSTALLER), "install", "api.example", "tenant", "client"], env=env, check=True)

    registered = {}
    for line in calls.read_text().splitlines():
        if line.startswith("mcp add-json"):
            _, _, _, _, name, config = line.split(" ", 5)
            registered[name] = json.loads(config)
    apis = {name: config["headersHelper"].rsplit("--api ", 1)[1] for name, config in registered.items()}
    assert apis.pop("tc-trading") == "gateway"
    assert apis.pop("tc-trading-live") == "gateway"
    assert len(apis) == 10 and set(apis.values()) == {"workbench"}
    assert registered["tc-trading"]["url"] == "https://api.example/trading/mcp"


class _App:
    def __init__(self, accounts: list[dict], result: dict | None) -> None:
        self._accounts, self._result = accounts, result

    def get_accounts(self) -> list[dict]:
        return self._accounts

    def acquire_token_silent(self, scopes: list[str], account: dict, force_refresh: bool = False) -> dict | None:
        return self._result


def test_a_cached_token_is_handed_over() -> None:
    app = _App([{"username": "op"}], {"access_token": "t"})
    assert mcp_token.silent_token(app, mcp_token.WORKBENCH_SCOPE) == "t"
    assert mcp_token.headers_for("t", edge_marker=False) == {"Authorization": "Bearer t"}


@pytest.mark.parametrize(("accounts", "result"), [([], None), ([{"username": "op"}], {"error": "invalid_grant"})])
def test_without_a_usable_sign_in_it_refuses_and_names_login(accounts: list[dict], result: dict | None) -> None:
    with pytest.raises(mcp_token.Refused, match="login"):
        mcp_token.silent_token(_App(accounts, result), mcp_token.WORKBENCH_SCOPE)


def _cache(path: Path, *, expires_in: int, scope: str = mcp_token.WORKBENCH_SCOPE) -> Path:
    entry = {"client_id": "client", "realm": "tenant", "target": scope, "expires_on": str(1_000 + expires_in), "secret": "t"}
    path.write_text(json.dumps({"AccessToken": {"key": entry}}))
    return path


def _cached(cache: Path, **override: str) -> str | None:
    asked = {"tenant": "tenant", "client_id": "client", "scope": mcp_token.WORKBENCH_SCOPE, **override}
    return mcp_token.cached_token(cache, now=1_000.0, **asked)


def test_a_token_in_the_cache_file_is_handed_over_without_msal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cache = _cache(tmp_path / "cache.bin", expires_in=3600)
    monkeypatch.setattr(mcp_token.time, "time", lambda: 1_000.0)
    monkeypatch.setattr(mcp_token, "_application", lambda *_: pytest.fail("MSAL was asked"))
    assert mcp_token.main(["headers", "--tenant", "tenant", "--client-id", "client", "--cache", str(cache)]) == 0
    assert json.loads(capsys.readouterr().out) == {"Authorization": "Bearer t"}


@pytest.mark.parametrize(
    ("expires_in", "asked"),
    [
        (mcp_token.EXPIRY_MARGIN_SECONDS, {}),
        (3600, {"scope": mcp_token.GATEWAY_SCOPE}),
        (3600, {"client_id": "another"}),
        (3600, {"tenant": "another"}),
    ],
)
def test_a_token_near_its_end_or_for_somebody_else_is_left_to_msal(tmp_path: Path, expires_in: int, asked: dict) -> None:
    assert _cached(_cache(tmp_path / "cache.bin", expires_in=expires_in), **asked) is None


@pytest.mark.parametrize("content", ["", "not json", "[]", '{"AccessToken": {"key": {"secret": "t"}}}'])
def test_a_cache_that_is_not_a_readable_file_is_left_to_msal(tmp_path: Path, content: str) -> None:
    (tmp_path / "cache.bin").write_text(content)
    assert _cached(tmp_path / "cache.bin") is None
    assert _cached(tmp_path / "absent.bin") is None


class _DeviceApp:
    def __init__(self, flow: dict) -> None:
        self._flow, self.waited = flow, False

    def initiate_device_flow(self, scopes: list[str]) -> dict:
        return self._flow

    def acquire_token_by_device_flow(self, flow: dict) -> dict:
        self.waited = True
        return {"access_token": "t"}


def test_a_device_code_the_tenant_refuses_is_named_and_not_waited_for() -> None:
    app = _DeviceApp({"error": "invalid_client", "error_description": "public client flows are off"})
    with pytest.raises(mcp_token.Refused, match="public client flows are off"):
        mcp_token.device_code_sign_in(app)
    assert not app.waited
