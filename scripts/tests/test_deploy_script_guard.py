"""The guard on the deploy key's forced command: a change to `deploy.sh` passes only when the pull request quotes
the digest of exactly this script as installed on the server."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

import deploy_script_guard
from deploy_script_guard import INSTALLED, decide

CHECKS = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "checks.yml"
DIGEST = hashlib.sha256(b"#!/usr/bin/env bash\necho new\n").hexdigest()
OLD = hashlib.sha256(b"#!/usr/bin/env bash\necho old\n").hexdigest()


def described(*lines: str) -> list[str]:
    return ["## Summary\n\nChanges the release verb.\n\n" + "\n".join(lines)]


def test_a_commit_that_leaves_the_script_alone_passes_without_asking() -> None:
    assert decide(changed=False, digest=None, descriptions=[]).ok


@pytest.mark.parametrize(
    "line",
    [
        f"{DIGEST}  {INSTALLED}",
        f"{DIGEST} *{INSTALLED}",
        f"`{DIGEST.upper()}  {INSTALLED}`",
    ],
    ids=["sha256sum", "binary mode", "uppercase in backticks"],
)
def test_the_digest_of_this_script_on_the_server_passes(line: str) -> None:
    assert decide(changed=True, digest=DIGEST, descriptions=described(line)).ok


def test_a_change_with_no_confirmation_fails_and_says_how_to_install() -> None:
    decision = decide(changed=True, digest=DIGEST, descriptions=described("- [x] tested"))
    assert not decision.ok
    assert f"sha256sum {INSTALLED}" in decision.reason
    assert "install -o deploy -g deploy -m 0750" in decision.reason


def test_a_digest_from_before_the_last_push_fails() -> None:
    """Confirmed once, then the script changed again: the server holds the older one."""
    decision = decide(changed=True, digest=DIGEST, descriptions=described(f"{OLD}  {INSTALLED}"))
    assert not decision.ok
    assert "changed after it was installed" in decision.reason


@pytest.mark.parametrize(
    "path", [f"{INSTALLED}.new", "/tmp/deploy.sh", f"/home/ubuntu{INSTALLED}"]
)
def test_the_right_digest_for_another_file_is_not_the_installed_script(path: str) -> None:
    assert not decide(changed=True, digest=DIGEST, descriptions=described(f"{DIGEST}  {path}")).ok


def test_a_push_no_pull_request_describes_fails() -> None:
    """A direct push to `main`: red, so `deploy-vps` does not follow it on its own."""
    decision = decide(changed=True, digest=DIGEST, descriptions=[])
    assert not decision.ok
    assert "workflow_dispatch" in decision.reason


def test_deleting_the_script_fails() -> None:
    assert not decide(changed=True, digest=None, descriptions=described(f"{DIGEST}  {INSTALLED}")).ok


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "ci@example.invalid")
    _git(tmp_path, "config", "user.name", "ci")
    script = tmp_path / "deploy" / "scripts" / "deploy.sh"
    script.parent.mkdir(parents=True)
    script.write_bytes(b"#!/usr/bin/env bash\necho old\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "base")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(repository: Path, monkeypatch: pytest.MonkeyPatch, body: str, *, pull_request: str = "7") -> int:
    asked: list[str] = []

    def api(path: str) -> Any:
        asked.append(path)
        pull = {"number": 7, "body": body}
        return pull if path.endswith("/pulls/7") else [pull]

    monkeypatch.setattr(deploy_script_guard, "_gh_api", api)
    head = _git(repository, "rev-parse", "HEAD")
    base = _git(repository, "rev-parse", "HEAD^")
    code = deploy_script_guard.main(
        ["--base", base, "--head", head, "--repo", "o/r", "--pull-request", pull_request]
    )
    assert all(p.startswith("repos/o/r/") for p in asked)
    return code


def commit_new_script(repository: Path) -> None:
    (repository / "deploy" / "scripts" / "deploy.sh").write_bytes(b"#!/usr/bin/env bash\necho new\n")
    _git(repository, "commit", "-qam", "change deploy.sh")


def test_the_digest_is_of_the_committed_bytes(repository: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """What `sha256sum` on the server prints for an Ansible copy of the file is what the guard computes."""
    commit_new_script(repository)
    assert run(repository, monkeypatch, f"{DIGEST}  {INSTALLED}") == 0
    assert run(repository, monkeypatch, f"{OLD}  {INSTALLED}") == 1
    assert run(repository, monkeypatch, f"{DIGEST}  {INSTALLED}", pull_request="") == 0


def test_another_files_change_never_asks_github(repository: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (repository / "README.md").write_text("x\n")
    _git(repository, "add", ".")
    _git(repository, "commit", "-qm", "docs")
    monkeypatch.setattr(deploy_script_guard, "_gh_api", lambda path: pytest.fail(f"asked {path}"))
    head = _git(repository, "rev-parse", "HEAD")
    assert deploy_script_guard.main(["--base", "HEAD^", "--head", head, "--repo", "o/r"]) == 0


def test_the_guard_is_a_job_of_checks_so_a_red_one_stops_the_deploy() -> None:
    """`deploy-vps` follows a green `checks` run; a separate workflow would not stand in its way."""
    jobs = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))["jobs"]
    job = jobs["deploy-script"]
    assert job["needs"] == "changes"
    assert job["permissions"] == {"contents": "read", "pull-requests": "read"}
    assert "deploy-script" in jobs["changes"]["outputs"] and "base" in jobs["changes"]["outputs"]
    run_step = next(s for s in job["steps"] if "deploy_script_guard.py" in str(s.get("run", "")))
    assert run_step["env"]["BASE"] == "${{ needs.changes.outputs.base }}"
