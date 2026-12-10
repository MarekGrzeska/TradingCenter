"""What the session reads, rendered from the image on every start (`claude-agent-access`): the permission settings, with
the account-writing tools allowed only when `AGENT_ACCOUNT_WRITES=on` — the live account's only when
`AGENT_LIVE_ACCOUNT_WRITES=on`, a switch of its own — and the MCP servers with their token helper, the chat channel
among them.

    python -m claude_agent.render settings <image settings.json> <out>
    python -m claude_agent.render mcp <out>
    python -m claude_agent.render token-refresh      # prints the command that renews both tokens
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ACCOUNT_WRITES = tuple(
    f"mcp__tc-trading__{tool}"
    for tool in (
        "place_order",
        "close_position",
        "amend_stops",
        "cancel_working_order",
        "switch_active_account",
        "top_up_demo_account",
    )
)

# The live account's writes (`live-account-trading`): no switch and no top-up exist there. Opening the demo account's
# writes never opens these.
LIVE_ACCOUNT_WRITES = tuple(
    f"mcp__tc-trading-live__{tool}"
    for tool in ("place_order", "close_position", "amend_stops", "cancel_working_order")
)

# name, path on the API host, the API its token is for — the same as `scripts/claude-mcp.sh`, but chart tools.
SURFACES = (
    ("tc-market", "/market/mcp", "workbench"),
    ("tc-polymarket", "/polymarket/mcp", "workbench"),
    ("tc-social", "/social/mcp", "workbench"),
    ("tc-telegram", "/telegram/mcp", "workbench"),
    ("tc-youtube", "/youtube/mcp", "workbench"),
    ("tc-alerts", "/alerts/mcp", "workbench"),
    ("tc-strategies", "/strategies/mcp", "workbench"),
    ("tc-team-tools", "/team-tools/mcp", "workbench"),
    ("tc-automations", "/automations/mcp", "workbench"),
    ("tc-trading", "/trading/mcp", "gateway"),
    ("tc-trading-live", "/trading-live/mcp", "gateway"),
)

HELPER = "/opt/agent/venv/bin/python /opt/agent/bin/mcp_token.py"

# The channel that brings what the operator writes to Claude Code in the terminal or the iPhone app (`agent-claude-code`):
# a server of the image, started by the session, reaching the workbench through the edge with the same helper.
CHAT_CHANNEL = "tc-chat"
CHAT_CHANNEL_SCRIPT = "/opt/agent/channel/server.mjs"


# A surface a run may be given beside the session's (`claude-agent-automations`): its drawings.
RUN_SURFACES = (("tc-chart-tools", "/chart-tools/mcp", "workbench"),)

# Denied to every run whatever its automation names, and whatever AGENT_ACCOUNT_WRITES says: the workbench refuses these
# tools in a profile already; this holds if it did not. A run has no shell, writes no file and reads none of the
# container's secrets — the subscription's login, the operator's token, the session's conversations.
RUN_DENY = (
    "Bash",
    "Edit",
    "Write",
    "NotebookEdit",
    *ACCOUNT_WRITES,
    *LIVE_ACCOUNT_WRITES,
    "mcp__tc-trading",
    "mcp__tc-trading-live",
    "mcp__tc-telegram",
    "mcp__tc-team-tools",
    "mcp__tc-chat",
    "mcp__plugin_telegram_telegram",
    "mcp__tc-alerts__create_alert_rule",
    "mcp__tc-alerts__replace_alert_rule",
    "mcp__tc-alerts__delete_alert_rule",
    "mcp__tc-alerts__switch_alert_rule",
    "mcp__tc-automations__save_skill",
    "mcp__tc-automations__save_automation",
    "mcp__tc-automations__run_automation",
    "mcp__tc-automations__claim_run",
    "mcp__tc-automations__finish_run",
    "Read(~/.claude/.credentials.json)",
    "Read(~/.claude/.claude.json)",
    "Read(~/.claude/*.bin)",
    "Read(~/.claude/channels/**)",
    "Read(~/.claude/agent-state/**)",
    "Read(~/.claude/projects/-home-agent-work/**)",
    "Read(//home/agent/work/**)",
    "Read(//opt/**)",
    "Read(//proc/**)",
    "Read(//etc/**)",
)


def project_dir_name(directory: str) -> str:
    """Claude Code keeps a project's transcripts, and what WebFetch downloads, in a directory named after it."""
    return re.sub(r"[^A-Za-z0-9]", "-", directory)


def run_settings(tools: list[str], *, config_dir: str, transcripts: str) -> dict[str, Any]:
    """A run's settings, from its automation's tools alone. Every run may use its skill and read the run's own directory;
    `Read` in the profile adds the files its WebFetch saved. Everything not allowed here is refused without asking
    (`dontAsk`)."""
    allow: list[str] = ["Skill", "Read(./**)"]
    for tool in tools:
        if tool == "Read":
            allow.append(f"Read(/{config_dir}/projects/{transcripts}/**)")
        elif tool not in allow:
            allow.append(tool)
    return {
        "model": "opus",
        "permissions": {
            "defaultMode": "dontAsk",
            "disableBypassPermissionsMode": "disable",
            "allow": allow,
            "deny": list(RUN_DENY),
        },
        "enabledMcpjsonServers": sorted(run_server_names(tools)),
    }


def run_server_names(tools: list[str]) -> set[str]:
    return {tool.split("__")[1] for tool in tools if tool.startswith("mcp__") and tool.count("__") >= 2}


def token_helper(env: Mapping[str, str], command: str = "headers") -> str:
    tenant, client = env["ENTRA_TENANT_ID"], env["AGENT_ENTRA_CLIENT_ID"]
    cache = Path(env.get("CLAUDE_CONFIG_DIR", "/home/agent/.claude")) / "tc-token-cache.bin"
    return f"{HELPER} {command} --tenant {tenant} --client-id {client} --cache {cache}"


def run_servers(tools: list[str], env: Mapping[str, str]) -> dict[str, Any]:
    """Only the surfaces a run's tools are on, and never one that can write to an account or send a message."""
    wanted = run_server_names(tools)
    known = {name: (path, api) for name, path, api in (*SURFACES, *RUN_SURFACES)}
    closed = {"tc-trading", "tc-trading-live", "tc-telegram", "tc-team-tools"}
    helper = token_helper(env)
    return {
        "mcpServers": {
            name: {
                "type": "http",
                "url": f"https://{env['API_HOST']}{known[name][0]}",
                "headersHelper": f"{helper} --api {known[name][1]}",
            }
            for name in sorted(wanted)
            if name in known and name not in closed
        }
    }


def account_writes_on(env: Mapping[str, str]) -> bool:
    """Only the exact word: a typo or an empty value must leave the account closed, never open it."""
    return env.get("AGENT_ACCOUNT_WRITES", "") == "on"


def live_account_writes_on(env: Mapping[str, str]) -> bool:
    return env.get("AGENT_LIVE_ACCOUNT_WRITES", "") == "on"


def settings(image: dict[str, Any], *, writes: bool, live_writes: bool = False) -> dict[str, Any]:
    rendered = json.loads(json.dumps(image))
    permissions = rendered.setdefault("permissions", {})
    every_write = (*ACCOUNT_WRITES, *LIVE_ACCOUNT_WRITES)
    deny = [rule for rule in permissions.get("deny", []) if rule not in every_write]
    allow = [rule for rule in permissions.get("allow", []) if rule not in every_write]
    for switched_on, rules in ((writes, ACCOUNT_WRITES), (live_writes, LIVE_ACCOUNT_WRITES)):
        (allow if switched_on else deny).extend(rules)
    permissions["allow"], permissions["deny"] = allow, deny
    rendered["enabledMcpjsonServers"] = [*(name for name, _, _ in SURFACES), CHAT_CHANNEL]
    return rendered


def mcp_servers(env: Mapping[str, str]) -> dict[str, Any]:
    host = env["API_HOST"]
    helper = token_helper(env)
    servers: dict[str, Any] = {
        name: {
            "type": "http",
            "url": f"https://{host}{path}",
            "headersHelper": f"{helper} --api {api}",
        }
        for name, path, api in SURFACES
    }
    servers[CHAT_CHANNEL] = {
        "type": "stdio",
        "command": "node",
        "args": [CHAT_CHANNEL_SCRIPT],
        "env": {
            "TC_CHAT_RELAY_URL": f"https://{host}/claude-code/mcp",
            "TC_CHAT_HEADERS_COMMAND": f"{helper} --api workbench",
        },
    }
    return {"mcpServers": servers}


def main(argv: list[str]) -> int:
    match argv:
        case ["settings", source, out]:
            image = json.loads(Path(source).read_text(encoding="utf-8"))
            document = settings(
                image,
                writes=account_writes_on(os.environ),
                live_writes=live_account_writes_on(os.environ),
            )
        case ["mcp", out]:
            document = mcp_servers(os.environ)
        case ["token-refresh"]:
            print(token_helper(os.environ, "refresh"))
            return 0
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    Path(out).write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
