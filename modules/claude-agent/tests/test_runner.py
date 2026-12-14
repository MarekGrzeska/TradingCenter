"""claude-agent-automations: the runner's decisions — how a run ended, what its directory holds, what it may use — and one
tick against a stand-in workbench and a stand-in Claude Code."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from claude_agent import render, runner
from claude_agent.runner import Paths, Unreachable, outcome, safe_path

MODULE = Path(__file__).parents[1]
ENV = {"API_HOST": "api.example", "ENTRA_TENANT_ID": "t", "AGENT_ENTRA_CLIENT_ID": "c", "CLAUDE_BIN": "claude"}
TOOLS = ["WebFetch", "Read", "mcp__tc-market__get_candles", "mcp__tc-chart-tools__draw_on_chart",
         "mcp__tc-automations__save_artifact"]


def claimed(run_id: int = 7, **skill_files: str) -> dict[str, Any]:
    return {
        "id": run_id,
        "automation": "psv-us100",
        "input": {"url": "https://comparic.pl/strategia-psv"},
        "tools": TOOLS,
        "timeout_minutes": 20,
        "skill": {
            "name": "psv-us100",
            "revision": 3,
            "skill_md": "---\nname: psv-us100\n---\n# PSV",
            "files": [{"path": p, "content": c} for p, c in skill_files.items()],
        },
    }


def report(**fields: Any) -> str:
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 9, "duration_ms": 1,
                       **fields})


@pytest.mark.parametrize(
    ("kwargs", "status", "reason"),
    [
        ({"stdout": report(result="Zapisałem analizę PSV.")}, "completed", None),
        ({"stdout": report(result="Szukałem…\nFAILED: artykułu nie ma pod tym adresem")}, "failed",
         "artykułu nie ma pod tym adresem"),
        ({"stdout": report(is_error=True, subtype="error_max_turns", num_turns=301), "max_turns": 300}, "failed",
         "turn limit: stopped after 301 turns, the automation's limit of 300"),
        ({"stdout": report(is_error=True, result="Invalid API key · Please run /login")}, "failed",
         "login: the subscription's login on the agent is gone; sign in again"),
        ({"stdout": "", "stderr": "segfault"}, "failed", "the process left no report (exit 1): segfault"),
        ({"stdout": "", "timed_out": True}, "failed", "timeout: still running after 20 minutes"),
    ],
)
def test_how_a_run_ended_is_read_from_what_its_process_left(kwargs: dict, status: str, reason: str | None) -> None:
    args = {"exit_code": 1, "stdout": "", "stderr": "", "timed_out": False, "timeout_minutes": 20, **kwargs}

    ended = outcome(**args)

    assert (ended.status, ended.reason) == (status, reason)


@pytest.mark.parametrize("path", ["../CLAUDE.md", "/etc/passwd", "a/../../b", "a\\b", ""])
def test_a_skill_file_that_would_land_outside_its_skill_is_not_written(path: str) -> None:
    assert safe_path(path) is None


def test_the_run_directory_holds_the_skill_its_instructions_and_only_the_named_surfaces(tmp_path: Path) -> None:
    run = claimed(**{"references/slownik.md": "PSV — pojęcia", "../escape.md": "x"})
    run["tools"] = [*TOOLS, "mcp__tc-trading__place_order"]
    settings = runner.prepare(tmp_path / "7", run, image=MODULE / "agent", env=ENV, config_dir=Path("/home/agent/.claude"))

    skill = tmp_path / "7" / ".claude" / "skills" / "psv-us100"
    assert (skill / "references" / "slownik.md").read_text() == "PSV — pojęcia"
    assert not (tmp_path / "7" / ".claude" / "skills" / "escape.md").exists()
    assert (tmp_path / "7" / "CLAUDE.md").read_text().startswith("# An automation run")
    servers = json.loads((tmp_path / "7" / ".mcp.json").read_text())["mcpServers"]
    assert sorted(servers) == ["tc-automations", "tc-chart-tools", "tc-market"]
    assert servers["tc-chart-tools"]["url"] == "https://api.example/chart-tools/mcp"
    permissions = json.loads(settings.read_text())["permissions"]
    assert "mcp__tc-trading__place_order" in permissions["deny"]
    assert f"Read(//home/agent/.claude/projects/{render.project_dir_name(str(tmp_path / '7'))}/**)" in permissions["allow"]


@pytest.mark.parametrize("writes", ["on", "off"])
def test_the_account_switches_do_not_change_what_a_run_may_use(monkeypatch, writes: str) -> None:
    monkeypatch.setenv("AGENT_ACCOUNT_WRITES", writes)
    monkeypatch.setenv("AGENT_LIVE_ACCOUNT_WRITES", writes)

    rendered = render.run_settings(TOOLS, config_dir="/home/agent/.claude", transcripts="x")

    assert rendered == render.run_settings(TOOLS, config_dir="/home/agent/.claude", transcripts="x")
    assert not set(rendered["permissions"]["allow"]) & {*render.ACCOUNT_WRITES, *render.LIVE_ACCOUNT_WRITES}
    assert {"Bash", "Edit", "Write", "mcp__tc-telegram", "mcp__tc-automations__save_skill"} <= set(
        rendered["permissions"]["deny"]
    )


@pytest.mark.parametrize(("given", "limit"), [(300, 300), (None, 80), (0, 80), (1000, 80), (True, 80)])
def test_the_turn_limit_is_the_claims_or_80(given: Any, limit: int) -> None:
    run = claimed() | ({} if given is None else {"max_turns": given})

    assert runner.turns(run) == limit
    assert runner.command("claude", run, settings="s", max_turns=runner.turns(run))[-1] == str(limit)


def test_a_run_is_started_with_its_own_settings_and_servers_alone() -> None:
    argv = runner.command("claude", claimed(), settings="/r/7/run-settings.json", max_turns=80)

    assert argv[:2] == ["claude", "-p"]
    assert "Pass run_id=7" in argv[2]
    assert argv[3:] == [
        "--output-format", "json", "--setting-sources", "project", "--strict-mcp-config", "--mcp-config", ".mcp.json",
        "--settings", "/r/7/run-settings.json", "--permission-mode", "dontAsk", "--max-turns", "80",
    ]


class Workbench:
    """The two tools the runner calls, and whether finishing is out of reach."""

    def __init__(self, waiting: list[dict[str, Any]], reachable: bool = True) -> None:
        self.waiting, self.reachable, self.calls = waiting, reachable, []

    def __call__(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(name)
        if name == "finish_run" and not self.reachable:
            raise Unreachable("connection refused")
        if name == "claim_run":
            return {"run": self.waiting.pop(0) if self.waiting else None}
        return {}


def _paths(tmp_path: Path) -> Paths:
    (tmp_path / "state").mkdir()
    return Paths(runs=tmp_path / "runs", state=tmp_path / "state", config=tmp_path / "config", image=MODULE / "agent")


def _tick(paths: Paths, workbench: Workbench) -> str:
    def execute(argv, cwd, timeout):
        return 0, report(result="Zapisałem analizę."), "", False

    return runner.tick(ENV, paths, call=workbench, execute=execute, log=lambda _: None)


def test_a_claimed_run_is_executed_and_reported_completed(tmp_path: Path) -> None:
    workbench = Workbench([claimed()])

    assert _tick(_paths(tmp_path), workbench) == "completed"
    assert workbench.calls == ["claim_run", "finish_run"]


def test_an_undelivered_report_goes_before_the_next_claim(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    offline = Workbench([claimed(7), claimed(8)], reachable=False)
    _tick(paths, offline)

    assert _tick(paths, offline) == "waiting"
    assert offline.calls == ["claim_run", "finish_run", "finish_run"]

    offline.reachable = True
    _tick(paths, offline)
    assert offline.calls[3:] == ["finish_run", "claim_run", "finish_run"]
    assert not paths.pending.exists()


def test_nothing_waiting_is_an_idle_tick(tmp_path: Path) -> None:
    assert _tick(_paths(tmp_path), Workbench([])) == "idle"


def test_a_key_of_the_api_in_the_environment_fails_the_run_without_starting_it(tmp_path: Path) -> None:
    workbench, started = Workbench([claimed()]), []

    def execute(argv, cwd, timeout):
        started.append(argv)
        return 0, report(result="x"), "", False

    ended = runner.tick({**ENV, "ANTHROPIC_API_KEY": "sk-x"}, _paths(tmp_path), call=workbench, execute=execute,
                        log=lambda _: None)

    assert (ended, started, workbench.calls) == ("failed", [], ["claim_run", "finish_run"])
