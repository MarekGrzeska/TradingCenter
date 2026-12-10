# /// script
# requires-python = ">=3.12"
# dependencies = ["msal>=1.31", "msal-extensions>=1.2"]
# ///
"""The operator's token for production's tool surfaces, for Claude Code's `headersHelper` (`operator-mcp-access`).

    uv run --script scripts/mcp_token.py login   --tenant <id> --client-id <id>   # a browser, once
    uv run --script scripts/mcp_token.py headers --tenant <id> --client-id <id> --api workbench|gateway
    ... refresh --cache <file>   # new tokens for both APIs, before a session starts a helper per server at once
    ... login --device-code --cache <file>   # the agent on the server (`operator-agent-on-telegram`): no browser there

`headers` is silent or it fails: Claude Code gives a helper ten seconds and no screen, so a sign-in it would need is a
refusal naming `login`. `--api` is written into each server's registration by `claude-mcp.sh`: trading-mcp checks tokens
for the gateway's API, every other surface for the workbench's. The cache is the macOS keychain where there is one, a
file readable by the operator alone otherwise; nothing here prints a token anywhere but stdout."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

WORKBENCH_SCOPE = "api://tradingcenter-agent/access_as_user"
GATEWAY_SCOPE = "api://tradingcenter-capital-gateway/access_as_user"
SCOPES = {"workbench": WORKBENCH_SCOPE, "gateway": GATEWAY_SCOPE}
CACHE = Path.home() / ".cache" / "tradingcenter" / "mcp-token-cache.bin"
# MSAL's own margin: a token this close to its end is refreshed rather than handed over.
EXPIRY_MARGIN_SECONDS = 300


class Refused(Exception):
    """Said on stderr, exit 1: Claude Code then shows the server as failed rather than connecting without a token."""


def headers_for(token: str, *, edge_marker: bool) -> dict[str, str]:
    """`edge_marker` is for a workbench run locally with SERVER_MODE, where no Caddy writes the marker the door reads."""
    headers = {"Authorization": f"Bearer {token}"}
    if edge_marker:
        headers["X-TC-Edge"] = "1"
    return headers


def cached_token(cache: Path, *, tenant: str, client_id: str, scope: str, now: float) -> str | None:
    """A token still good, read from MSAL's cache file without MSAL: importing it is half a CPU-second, and Claude Code
    starts a helper per server at once — twelve on the agent's one CPU took 8 s of the ten (10 Dec 2026). `None` for a
    keychain, an expired token or a shape not understood: MSAL is asked then."""
    try:
        entries = list(json.loads(cache.read_text(encoding="utf-8"))["AccessToken"].values())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    for entry in entries:
        try:
            mine = entry["client_id"] == client_id and entry["realm"] == tenant and scope in entry["target"].split()
            if mine and int(entry["expires_on"]) - now > EXPIRY_MARGIN_SECONDS:
                return str(entry["secret"])
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return None


def silent_token(app: Any, scope: str, *, force_refresh: bool = False) -> str:
    accounts = app.get_accounts()
    if not accounts:
        raise Refused(f"nobody is signed in: run `uv run --script {__file__} login` with the same tenant and client id")
    result = app.acquire_token_silent([scope], account=accounts[0], force_refresh=force_refresh)
    if not result or "access_token" not in result:
        detail = (result or {}).get("error_description", "no token in the cache and no refresh token that works")
        raise Refused(f"no token for {scope}: {detail}. Sign in again with `login`.")
    return result["access_token"]


def _application(tenant: str, client_id: str, cache: Path = CACHE) -> Any:
    import msal
    from msal_extensions import FilePersistence, PersistedTokenCache, build_encrypted_persistence

    cache.parent.mkdir(parents=True, exist_ok=True)
    try:
        persistence = build_encrypted_persistence(str(cache))
    except Exception:  # noqa: BLE001 - no keychain or keyring here: the file, readable by the operator alone
        persistence = FilePersistence(str(cache))
        cache.touch(mode=0o600, exist_ok=True)
        os.chmod(cache, 0o600)
    return msal.PublicClientApplication(
        client_id,
        authority=f"https://login.microsoftonline.com/{tenant}",
        token_cache=PersistedTokenCache(persistence),
    )


def _claims(token: str) -> dict[str, Any]:
    """Read for the summary `login` prints, never trusted: the processes verify the signature themselves."""
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def device_code_sign_in(app: Any) -> dict[str, Any]:
    """The code and the address go to stderr for the operator to open on any device; this waits for them, up to the
    code's own expiry. Never what `headers` does: Claude Code gives that ten seconds."""
    flow = app.initiate_device_flow(scopes=[WORKBENCH_SCOPE])
    if "user_code" not in flow:
        raise Refused(f"no device code: {flow.get('error_description', flow.get('error'))}")
    print(flow["message"], file=sys.stderr)
    return app.acquire_token_by_device_flow(flow)


def login(app: Any, *, device_code: bool = False) -> None:
    if device_code:
        result = device_code_sign_in(app)
    else:
        result = app.acquire_token_interactive([WORKBENCH_SCOPE], prompt="select_account")
    if "access_token" not in result:
        raise Refused(f"sign-in failed: {result.get('error_description', result.get('error'))}")
    for scope in (WORKBENCH_SCOPE, GATEWAY_SCOPE):
        claims = _claims(silent_token(app, scope))
        roles = ", ".join(claims.get("roles", [])) or "none — the door will refuse every tool"
        print(f"{scope}: {claims.get('preferred_username') or claims.get('upn')} · roles: {roles}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("login", "headers", "refresh", "logout"))
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--client-id", required=True)
    # Named, not read off the server's address: a wrong guess is a 401 that Claude Code reports as a failed sign-in.
    parser.add_argument("--api", choices=sorted(SCOPES), default="workbench")
    parser.add_argument("--edge-marker", action="store_true", help="add X-TC-Edge for a local SERVER_MODE workbench")
    parser.add_argument("--device-code", action="store_true", help="sign in with a code on another device (login only)")
    parser.add_argument("--cache", type=Path, default=CACHE, help="the token cache file (default: per user)")
    args = parser.parse_args(argv)

    try:
        if args.command == "headers":
            scope = SCOPES[args.api]
            token = cached_token(args.cache, tenant=args.tenant, client_id=args.client_id, scope=scope, now=time.time())
            token = token or silent_token(_application(args.tenant, args.client_id, args.cache), scope)
            print(json.dumps(headers_for(token, edge_marker=args.edge_marker)))
            return 0
        app = _application(args.tenant, args.client_id, args.cache)
        if args.command == "login":
            login(app, device_code=args.device_code)
        elif args.command == "refresh":
            for scope in SCOPES.values():
                silent_token(app, scope, force_refresh=True)
        else:
            for account in app.get_accounts():
                app.remove_account(account)
    except Refused as refusal:
        print(f"mcp_token: {refusal}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
