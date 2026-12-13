"""move-from-azure-to-vps, `vps-deployment`: the script behind the deploy key. It is the whole of what that key can do, so
what it refuses is checked by running it — against a temporary application directory and no Docker."""

from __future__ import annotations

import io
import os
import pathlib
import shutil
import subprocess
import tarfile

import pytest

DEPLOY = pathlib.Path(__file__).resolve().parent.parent.parent / "deploy"
SCRIPT = DEPLOY / "scripts" / "deploy.sh"
SH = shutil.which("sh")

pytestmark = pytest.mark.skipif(SH is None, reason="needs a POSIX shell")


@pytest.fixture
def app_dir(tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "env.required").write_text("# comment\n\nFIRST\nSECOND\n", encoding="utf-8")
    (tmp_path / "www").mkdir()
    (tmp_path / "postgres").mkdir()
    return tmp_path


def run(app_dir: pathlib.Path, command: str, stdin: bytes = b"") -> subprocess.CompletedProcess[bytes]:
    assert SH is not None
    env = {**os.environ, "APP_DIR": str(app_dir), "SSH_ORIGINAL_COMMAND": command}
    return subprocess.run([SH, str(SCRIPT)], input=stdin, capture_output=True, env=env, timeout=30, check=False)


def tar_of(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, content in files.items():
            data = content.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def test_a_complete_environment_is_written(app_dir: pathlib.Path) -> None:
    result = run(app_dir, "env", b"FIRST=a\nSECOND=b\nEXTRA=c\n")
    assert result.returncode == 0, result.stderr
    assert (app_dir / ".env").read_text(encoding="utf-8") == "FIRST=a\nSECOND=b\nEXTRA=c\n"


@pytest.mark.skipif(os.name == "nt", reason="file modes are not a Windows notion")
def test_the_environment_is_readable_by_its_owner_alone(app_dir: pathlib.Path) -> None:
    run(app_dir, "env", b"FIRST=a\nSECOND=b\n")
    assert (app_dir / ".env").stat().st_mode & 0o077 == 0


@pytest.mark.parametrize("body", [b"FIRST=a\n", b"FIRST=a\nSECOND=\n", b"FIRST=a\n# SECOND=b\n"])
def test_an_environment_missing_a_name_is_refused_and_changes_nothing(app_dir, body) -> None:
    (app_dir / ".env").write_text("FIRST=old\nSECOND=old\n", encoding="utf-8")
    result = run(app_dir, "env", body)
    assert result.returncode != 0
    assert b"SECOND" in result.stderr
    assert (app_dir / ".env").read_text(encoding="utf-8") == "FIRST=old\nSECOND=old\n"


def test_a_refusal_never_prints_a_value(app_dir: pathlib.Path) -> None:
    result = run(app_dir, "env", b"FIRST=hunter2-the-secret\n")
    assert b"hunter2" not in result.stdout + result.stderr


@pytest.mark.parametrize(
    "command",
    ["", "reboot", "release", "release abc;touch /tmp/x", "release $(id)", "release ../../etc", "www /etc", "env; id"],
)
def test_anything_but_the_verbs_is_refused(app_dir: pathlib.Path, command: str) -> None:
    assert run(app_dir, command).returncode != 0


def test_a_front_end_is_swapped_in_whole(app_dir: pathlib.Path) -> None:
    (app_dir / "www" / "terminal").mkdir()
    (app_dir / "www" / "terminal" / "stale.js").write_text("old", encoding="utf-8")
    result = run(app_dir, "www terminal", tar_of({"index.html": "<h1>new</h1>", "assets/app.js": "x"}))
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in (app_dir / "www" / "terminal").iterdir()) == ["assets", "index.html"]


def test_a_front_end_without_a_page_leaves_the_old_one(app_dir: pathlib.Path) -> None:
    (app_dir / "www" / "pocket").mkdir()
    (app_dir / "www" / "pocket" / "index.html").write_text("old", encoding="utf-8")
    result = run(app_dir, "www pocket", tar_of({"app.js": "x"}))
    assert result.returncode != 0
    assert (app_dir / "www" / "pocket" / "index.html").read_text(encoding="utf-8") == "old"


def test_sync_refuses_an_archive_that_lacks_a_file(app_dir: pathlib.Path) -> None:
    result = run(app_dir, "sync", tar_of({"docker-compose.yml": "x"}))
    assert result.returncode != 0
    assert not (app_dir / "docker-compose.yml").exists()


# `release` against a Docker that answers "healthy" to everything, and an edge that records what it was handed: what the
# shared edge receives is written from `.env`, so what reaches it is checked here.
FAKE_DOCKER = """#!/bin/sh
case "$*" in
  *" ps -q "*) echo id ;;
  inspect*) echo "running healthy" ;;
esac
"""
FAKE_EDGE = """#!/bin/sh
echo "$*" > "$EDGE_LOG.args"
cat > "$EDGE_LOG.site"
exit "${EDGE_EXIT:-0}"
"""
HOSTS_ENV = "API_HOST='api.example.test'\nGATEWAY_HOST='gw.example.test'\nTERMINAL_HOST='t.example.test'\nPOCKET_HOST='p.example.test'\n"


def release(app_dir: pathlib.Path, env_file: str, edge_exit: int = 0) -> subprocess.CompletedProcess[bytes]:
    bin_dir = app_dir / "bin"
    bin_dir.mkdir()
    for name, body in (("docker", FAKE_DOCKER), ("edge-site", FAKE_EDGE)):
        (bin_dir / name).write_text(body, encoding="utf-8")
        (bin_dir / name).chmod(0o755)
    shutil.copy(DEPLOY / "edge-site.caddy", app_dir / "edge-site.caddy")
    (app_dir / ".env").write_text(env_file, encoding="utf-8")
    (app_dir / "tags.env").write_text("GATEWAY_TAG=old\n", encoding="utf-8")
    assert SH is not None
    env = {
        **os.environ,
        "APP_DIR": str(app_dir),
        "SSH_ORIGINAL_COMMAND": "release abc123",
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "EDGE_SITE": str(bin_dir / "edge-site"),
        "EDGE_LOG": str(app_dir / "edge"),
        "EDGE_EXIT": str(edge_exit),
    }
    return subprocess.run([SH, str(SCRIPT)], capture_output=True, env=env, timeout=30, check=False)


@pytest.mark.skipif(os.name == "nt", reason="fake executables on PATH")
def test_a_release_registers_the_four_names_from_the_environment_at_the_edge(app_dir: pathlib.Path) -> None:
    result = release(app_dir, HOSTS_ENV)
    assert result.returncode == 0, result.stderr
    assert (app_dir / "edge.args").read_text(encoding="utf-8").split() == ["put", "tradingcenter", "tradingcenter-edge"]
    site = (app_dir / "edge.site").read_text(encoding="utf-8")
    assert "api.example.test, gw.example.test, t.example.test, p.example.test {" in site
    assert "@" not in site.split("{", 1)[0].splitlines()[-1]


@pytest.mark.skipif(os.name == "nt", reason="fake executables on PATH")
@pytest.mark.parametrize("value", ["'api.example.test {\\n}'", "'a/b'", "''", "'-x'"])
def test_a_name_that_is_not_a_host_never_reaches_the_edge(app_dir: pathlib.Path, value: str) -> None:
    result = release(app_dir, HOSTS_ENV.replace("'api.example.test'", value))
    assert result.returncode != 0
    assert not (app_dir / "edge.args").exists()
    assert (app_dir / "tags.env").read_text(encoding="utf-8") == "GATEWAY_TAG=old\n"


@pytest.mark.skipif(os.name == "nt", reason="fake executables on PATH")
def test_a_refusal_at_the_edge_stops_the_release_before_anything_starts(app_dir: pathlib.Path) -> None:
    result = release(app_dir, HOSTS_ENV, edge_exit=1)
    assert result.returncode != 0
    assert b"edge refused" in result.stderr
    assert (app_dir / "tags.env").read_text(encoding="utf-8") == "GATEWAY_TAG=old\n"
