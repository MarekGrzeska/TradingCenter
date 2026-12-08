# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.27", "pyyaml>=6"]
# ///
"""Uploads a skill directory to production's skill store as its next revision (`automations-skills-artifacts`, 2.4).

    uv run --script scripts/skill_push.py .claude/skills/psv-us100

The database is the truth; the repository is where the operator edits. SKILL.md's front matter gives the name and the
description, every other text file goes with it by relative path, and a file that is not text is skipped with a warning.
The address and the token come from the `tc-automations` registration `scripts/claude-mcp.sh install` wrote into
`~/.claude.json`, so this needs nothing Claude Code at the desk does not already have."""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

SKIPPED_DIRECTORIES = {"__pycache__", ".git", "node_modules", ".venv"}
REGISTRATION = Path.home() / ".claude.json"
PROTOCOL = "2025-06-18"


class Refused(Exception):
    pass


def front_matter(skill_md: str) -> dict[str, Any]:
    import yaml

    if not skill_md.startswith("---"):
        raise Refused("SKILL.md has no front matter: it needs `name:` and `description:` between two `---` lines")
    _, block, _ = skill_md.split("---", 2)
    meta = yaml.safe_load(block) or {}
    if not meta.get("name") or not meta.get("description"):
        raise Refused("SKILL.md's front matter needs both `name:` and `description:`")
    return meta


def collect(directory: Path) -> tuple[str, dict[str, str], list[str]]:
    """SKILL.md, every other text file by its path under `directory`, and what was skipped and why."""
    main = directory / "SKILL.md"
    if not main.is_file():
        raise Refused(f"{directory} has no SKILL.md")
    files: dict[str, str] = {}
    skipped: list[str] = []
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory)
        if not path.is_file() or path == main:
            continue
        if any(part in SKIPPED_DIRECTORIES or part.startswith(".") for part in relative.parts):
            continue
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            skipped.append(f"{relative.as_posix()}: not UTF-8 text")
            continue
        if "\x00" in text:
            skipped.append(f"{relative.as_posix()}: binary")
            continue
        files[relative.as_posix()] = text
    return main.read_text(encoding="utf-8"), files, skipped


def registration(name: str, config: Path = REGISTRATION) -> tuple[str, str]:
    servers = json.loads(config.read_text(encoding="utf-8")).get("mcpServers", {})
    entry = servers.get(name)
    if not entry or "url" not in entry or "headersHelper" not in entry:
        raise Refused(f"{config} has no {name} server with a headersHelper: run scripts/claude-mcp.sh install first")
    return entry["url"], entry["headersHelper"]


def _result(response) -> dict[str, Any]:
    """The JSON-RPC answer, whether the server sent it as JSON or as one server-sent event."""
    if response.headers.get("content-type", "").startswith("text/event-stream"):
        for line in response.text.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:])
        raise Refused("the server answered with an empty event stream")
    return response.json()


def call_tool(url: str, headers: dict[str, str], tool: str, arguments: dict[str, Any], what: str) -> dict[str, Any]:
    """One tool call over the MCP HTTP transport; a refusal is raised whole, with every reason the tool gave."""
    import httpx

    base = {**headers, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    with httpx.Client(timeout=60) as client:
        opened = client.post(url, headers=base, json={
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "tc-push", "version": "1"}},
        })
        opened.raise_for_status()
        session = {**base, **({"mcp-session-id": opened.headers["mcp-session-id"]} if "mcp-session-id" in opened.headers else {})}
        client.post(url, headers=session, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        called = client.post(url, headers=session, json={
            "jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": arguments},
        })
        called.raise_for_status()
    answer = _result(called)
    result = answer.get("result") or {}
    if "error" in answer or result.get("isError"):
        text = "\n".join(part.get("text", "") for part in result.get("content", [])) or json.dumps(answer.get("error"))
        raise Refused(f"the store refused {what}:\n{text}")
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def save(url: str, headers: dict[str, str], arguments: dict[str, Any]) -> dict[str, Any]:
    return call_tool(url, headers, "save_skill", arguments, "the skill")


def token_headers(helper: str) -> dict[str, str]:
    """What the registration's headersHelper prints: the operator's token, fetched the way Claude Code fetches it."""
    return json.loads(subprocess.run(shlex.split(helper), capture_output=True, text=True, check=True).stdout)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--server", default="tc-automations", help="the registration in ~/.claude.json to use")
    args = parser.parse_args(argv)
    try:
        skill_md, files, skipped = collect(args.directory)
        meta = front_matter(skill_md)
        url, helper = registration(args.server)
        headers = token_headers(helper)
        saved = save(url, headers, {
            "name": meta["name"], "description": " ".join(str(meta["description"]).split()), "skill_md": skill_md,
            "files": files,
        })
    except (Refused, subprocess.CalledProcessError) as err:
        detail = err.stderr if isinstance(err, subprocess.CalledProcessError) else err
        print(f"skill_push: {detail}", file=sys.stderr)
        return 1
    for line in skipped:
        print(f"skipped {line}", file=sys.stderr)
    state = "a new revision" if saved["created"] else "unchanged, the newest revision"
    print(f"{saved['name']}: revision {saved['revision']} ({state}), {len(files)} file(s) beside SKILL.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
