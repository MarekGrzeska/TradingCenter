"""The automations runner (`claude-agent-automations`): every minute, under a file lock, it reports what the last run left
unreported, then claims at most one waiting run from the workbench, executes it as its own `claude -p` in a directory
of its own, and reports how it ended. The workbench never calls in: this container has no port.

Decisions are pure functions; the CLI at the bottom does the I/O.

    python -m claude_agent.runner tick
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from . import render, zero_api

PROTOCOL = "2025-06-18"
DEFAULT_MAX_TURNS = 80
MAX_TURNS = 400
KEEP_DAYS = 7
MAX_SUMMARY = 4000
FAILED = re.compile(r"^\s*FAILED:\s*(.+)", re.MULTILINE)
# What Claude Code says when the subscription's login is gone, rather than a run that went wrong on its own.
LOGIN = re.compile(r"invalid api key|please run /login|oauth token (has )?expired|not logged in|authentication_error",
                   re.IGNORECASE)


# ---------------------------------------------------------------------------------------------------------------- pure


@dataclass(frozen=True)
class Outcome:
    status: str  # completed | failed
    reason: str | None
    summary: str | None
    result: dict[str, Any]


def turns(run: Mapping[str, Any]) -> int:
    """The claim's limit, or 80 from a workbench that sends none — an image ahead of the workbench, or behind it."""
    given = run.get("max_turns")
    if isinstance(given, int) and not isinstance(given, bool) and 1 <= given <= MAX_TURNS:
        return given
    return DEFAULT_MAX_TURNS


def outcome(
    *,
    exit_code: int | None,
    stdout: str,
    stderr: str,
    timed_out: bool,
    timeout_minutes: int,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> Outcome:
    """How a run ended, from what its process left: a timeout, a lost login, the turn limit, Claude Code's own error, the
    skill's own `FAILED:` line, or a completed run with its final text as the summary."""
    if timed_out:
        return Outcome("failed", f"timeout: still running after {timeout_minutes} minutes", None, {"timed_out": True})
    try:
        report = json.loads(stdout.strip().splitlines()[-1]) if stdout.strip() else {}
    except ValueError:
        report = {}
    if not isinstance(report, dict):
        report = {}
    text = str(report.get("result") or "")
    result = {
        key: report[key]
        for key in ("subtype", "num_turns", "duration_ms", "is_error", "session_id")
        if key in report
    }
    if isinstance(report.get("permission_denials"), list):
        result["permission_denials"] = [d.get("tool_name") for d in report["permission_denials"] if isinstance(d, dict)]
    result["exit_code"] = exit_code
    said = " ".join([text, stderr, " ".join(map(str, report.get("errors") or []))])
    if LOGIN.search(said):
        return Outcome("failed", "login: the subscription's login on the agent is gone; sign in again", None, result)
    if not report:
        tail = (stderr.strip() or stdout.strip())[-300:]
        return Outcome("failed", f"the process left no report (exit {exit_code}): {tail}", None, result)
    if report.get("subtype") == "error_max_turns":
        return Outcome(
            "failed",
            f"turn limit: stopped after {report.get('num_turns', max_turns)} turns, the automation's limit of {max_turns}",
            text[:MAX_SUMMARY] or None,
            result,
        )
    if report.get("is_error"):
        errors = "; ".join(map(str, report.get("errors") or [])) or text[:300]
        return Outcome("failed", f"{report.get('subtype', 'error')}: {errors}".strip(": "), text[:MAX_SUMMARY] or None,
                       result)
    failed = FAILED.search(text)
    if failed:
        return Outcome("failed", failed.group(1).strip()[:300], text[:MAX_SUMMARY], result)
    return Outcome("completed", None, text[:MAX_SUMMARY] or None, result)


def safe_path(path: str) -> PurePosixPath | None:
    """A skill file's path inside its skill directory, or None for one that would land outside it. The store refuses
    such paths already; this holds even if it did not."""
    pure = PurePosixPath(path)
    if pure.is_absolute() or not pure.parts or any(part in ("", ".", "..") for part in pure.parts) or "\\" in path:
        return None
    return pure


def prompt(run: Mapping[str, Any]) -> str:
    skill = run["skill"]["name"]
    return (
        f"Run the skill /{skill} for the automation \"{run['automation']}\" (run {run['id']}).\n"
        f"Input (JSON): {json.dumps(run['input'], ensure_ascii=False)}\n"
        f"Pass run_id={run['id']} to save_artifact and to every tool that asks for a run_id."
    )


def command(claude: str, run: Mapping[str, Any], *, settings: str, max_turns: int) -> list[str]:
    """Only the run's own settings and servers: no user settings of the container, so the session's Telegram plugin is
    not started a second time (design, decision 11; checked on the server, 0.1)."""
    return [
        claude, "-p", prompt(run),
        "--output-format", "json",
        "--setting-sources", "project",
        "--strict-mcp-config", "--mcp-config", ".mcp.json",
        "--settings", settings,
        "--permission-mode", "dontAsk",
        "--max-turns", str(max_turns),
    ]


# ------------------------------------------------------------------------------------------------------------ the call


class Unreachable(Exception):
    pass


def headers(helper: str) -> dict[str, str]:
    done = subprocess.run(shlex.split(helper), capture_output=True, text=True, check=False, timeout=30)
    if done.returncode != 0:
        raise Unreachable(f"the token helper refused: {done.stderr.strip()[-300:]}")
    return json.loads(done.stdout)


def _answer(raw: bytes, content_type: str) -> dict[str, Any]:
    text = raw.decode("utf-8")
    if content_type.startswith("text/event-stream"):
        for line in text.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:])
        raise Unreachable("the server answered with an empty event stream")
    return json.loads(text)


def call_tool(url: str, auth: Mapping[str, str], name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """One tool call over MCP's HTTP transport: initialize, then the call. The structured answer, or Unreachable."""
    base = {**auth, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

    def post(body: dict[str, Any], extra: Mapping[str, str]) -> tuple[bytes, Any]:
        request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**base, **extra}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read(), response.headers
        except (urllib.error.URLError, TimeoutError) as err:
            raise Unreachable(f"{url}: {err}") from err

    _, opened = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "runner", "version": "1"}}}, {})
    session = {"mcp-session-id": opened["mcp-session-id"]} if opened.get("mcp-session-id") else {}
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
    raw, answered = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                          "params": {"name": name, "arguments": arguments}}, session)
    answer = _answer(raw, answered.get("content-type", ""))
    result = answer.get("result") or {}
    if "error" in answer or result.get("isError"):
        text = " ".join(part.get("text", "") for part in result.get("content", [])) or json.dumps(answer.get("error"))
        raise Unreachable(f"{name} refused: {text[:500]}")
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


# ----------------------------------------------------------------------------------------------------- the directory


def prepare(run_dir: Path, run: Mapping[str, Any], *, image: Path, env: Mapping[str, str], config_dir: Path) -> Path:
    """The run's directory: its skill's revision laid out as a Claude Code skill, the run's CLAUDE.md from the image, and
    the settings and servers rendered from the automation's tools. The settings file's path."""
    if run_dir.exists():
        shutil.rmtree(run_dir)
    skill = run["skill"]
    skill_dir = run_dir / ".claude" / "skills" / skill["name"]
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(skill["skill_md"], encoding="utf-8")
    for item in skill["files"]:
        path = safe_path(item["path"])
        if path is None:
            continue
        target = skill_dir.joinpath(*path.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(item["content"], encoding="utf-8")
    shutil.copyfile(image / "run" / "CLAUDE.md", run_dir / "CLAUDE.md")
    transcripts = render.project_dir_name(str(run_dir))
    settings = run_dir / "run-settings.json"
    settings.write_text(
        json.dumps(render.run_settings(run["tools"], config_dir=str(config_dir), transcripts=transcripts), indent=2),
        encoding="utf-8",
    )
    (run_dir / ".mcp.json").write_text(json.dumps(render.run_servers(run["tools"], env), indent=2), encoding="utf-8")
    return settings


def tidy(runs_dir: Path, projects: Path, now: float, keep_days: int = KEEP_DAYS) -> list[str]:
    """Run directories and their transcripts older than a week: what is left for diagnosis is gone after that."""
    removed: list[str] = []
    cutoff = now - keep_days * 86400
    for parent, prefix in ((runs_dir, ""), (projects, render.project_dir_name(str(runs_dir)) + "-")):
        if not parent.is_dir():
            continue
        for entry in parent.iterdir():
            if entry.is_dir() and entry.name.startswith(prefix) and entry.stat().st_mtime < cutoff:
                shutil.rmtree(entry, ignore_errors=True)
                removed.append(str(entry))
    return removed


# ----------------------------------------------------------------------------------------------------------- the tick


@dataclass
class Paths:
    runs: Path
    state: Path
    config: Path
    image: Path

    @property
    def pending(self) -> Path:
        return self.state / "runner-pending.json"


def tick(
    env: Mapping[str, str],
    paths: Paths,
    *,
    call: Callable[[str, dict[str, Any]], dict[str, Any]],
    execute: Callable[[list[str], Path, int], tuple[int | None, str, str, bool]],
    log: Callable[[str], None],
) -> str:
    """One turn: deliver an undelivered report, else claim, execute, report. What happened, in a word. A report that
    cannot be delivered stops the turn before a claim: the next run would otherwise start while the last is still open."""
    if paths.pending.exists():
        report = json.loads(paths.pending.read_text(encoding="utf-8"))
        try:
            call("finish_run", report)
        except Unreachable as err:
            if "only a running run can be finished" in str(err):
                paths.pending.unlink()
                log(f"run {report['run_id']}: already ended on the workbench; report dropped")
                return "dropped"
            log(f"run {report['run_id']}: report still undelivered: {err}")
            return "waiting"
        paths.pending.unlink()
        log(f"run {report['run_id']}: report delivered late")
    claimed = call("claim_run", {}).get("run")
    if not claimed:
        return "idle"
    run_dir = paths.runs / str(claimed["id"])
    key = zero_api.problem(env, [paths.config / "settings.json"], paths.config)
    if key is not None:
        ended = Outcome("failed", f"zero-api: {key}", None, {})
        return _report(paths, claimed, ended, call, log)
    settings = prepare(run_dir, claimed, image=paths.image, env=env, config_dir=paths.config)
    max_turns = turns(claimed)
    argv = command(env.get("CLAUDE_BIN", "claude"), claimed, settings=str(settings), max_turns=max_turns)
    log(f"run {claimed['id']} ({claimed['automation']}): started, skill {claimed['skill']['name']} "
        f"rev {claimed['skill']['revision']}, at most {max_turns} turns")
    exit_code, stdout, stderr, timed_out = execute(argv, run_dir, int(claimed["timeout_minutes"]) * 60)
    (run_dir / "output.json").write_text(stdout, encoding="utf-8")
    ended = outcome(exit_code=exit_code, stdout=stdout, stderr=stderr, timed_out=timed_out,
                    timeout_minutes=int(claimed["timeout_minutes"]), max_turns=max_turns)
    return _report(paths, claimed, ended, call, log)


def _report(paths: Paths, claimed: Mapping[str, Any], ended: Outcome, call, log) -> str:
    """Kept on disk until the workbench takes it, so a report lost to a deploy is delivered on a later tick."""
    report = {"run_id": claimed["id"], "status": ended.status, "reason": ended.reason, "summary": ended.summary,
              "result": ended.result}
    paths.pending.write_text(json.dumps(report), encoding="utf-8")
    try:
        call("finish_run", report)
    except Unreachable as err:
        log(f"run {claimed['id']}: {ended.status}, report not delivered yet: {err}")
        return ended.status
    paths.pending.unlink()
    log(f"run {claimed['id']}: {ended.status}{'' if ended.reason is None else ' — ' + ended.reason}")
    return ended.status


def _execute(argv: list[str], cwd: Path, timeout_seconds: int) -> tuple[int | None, str, str, bool]:
    # The process's environment has no key of the API: zero_api refuses to start the container with one, and a run
    # inherits nothing the session does not.
    environment = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC_")}
    with subprocess.Popen(argv, cwd=cwd, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, start_new_session=True) as process:
        try:
            stdout, stderr = process.communicate(timeout=timeout_seconds)
            return process.returncode, stdout, stderr, False
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, 9)
            stdout, stderr = process.communicate()
            return None, stdout, stderr, True


def main(argv: list[str]) -> int:
    env = os.environ
    config = Path(env.get("CLAUDE_CONFIG_DIR", "/home/agent/.claude"))
    paths = Paths(
        runs=Path(env.get("AGENT_RUNS_DIR", "/home/agent/runs")),
        state=Path(env.get("AGENT_STATE_DIR", f"{config}/agent-state")),
        config=config,
        image=Path(env.get("AGENT_SRC", "/opt/agent/agent")),
    )

    def log(message: str) -> None:
        print(f"[runner {time.strftime('%Y-%m-%d %H:%M')}] {message}", flush=True)

    if argv != ["tick"]:
        print(__doc__, file=sys.stderr)
        return 2
    if not env.get("API_HOST"):
        return 0
    paths.runs.mkdir(parents=True, exist_ok=True)
    paths.state.mkdir(parents=True, exist_ok=True)
    with open(paths.state / "runner.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0  # the previous tick is still executing a run: one run at a time
        for gone in tidy(paths.runs, config / "projects", time.time()):
            log(f"removed {gone}")
        url = f"https://{env['API_HOST']}/automations/mcp"
        helper = render.token_helper(env) + " --api workbench"

        def call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
            return call_tool(url, headers(helper), name, arguments)

        try:
            tick(env, paths, call=call, execute=_execute, log=log)
        except Unreachable as err:
            log(f"the workbench is out of reach: {err}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
