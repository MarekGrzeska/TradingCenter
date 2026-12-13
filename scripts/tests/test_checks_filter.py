"""The `changes` filter in `checks.yml`, run rather than read: every other job depends on it, so a mistake is a
repository where no pull request runs anything. Iteration 1's unassigned variable was found by running it."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / ".github" / "workflows" / "checks.yml"
BASH = shutil.which("bash")


def _bash_has_associative_arrays() -> bool:
    """The step's own shell needs `declare -A`, which arrived in bash 4. macOS ships 3.2.57, so gating on
    "is there a bash" passed here and failed every test in the file. Ask the shell what it can do."""
    if BASH is None:
        return False
    probe = subprocess.run(
        [BASH, "-c", "declare -A probe"], capture_output=True, check=False
    )
    return probe.returncode == 0


pytestmark = pytest.mark.skipif(
    not _bash_has_associative_arrays(),
    reason="needs bash 4+ for `declare -A`; macOS ships 3.2 (CI runs Ubuntu)",
)


def filter_script() -> str:
    """The step's `run:` block from the line after the `git diff`: everything before it is the base-commit
    dance, which needs a GitHub event, and everything after needs only a list of file names."""
    workflow = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["changes"]["steps"]
    step = next(s for s in steps if s.get("id") == "filter")
    lines = step["run"].splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("changed=")) + 1
    return "\n".join(lines[start:])


def run_step(changed: list[str], cwd: Path) -> tuple[subprocess.CompletedProcess[str], str]:
    """The step's own shell on a synthetic diff. `cwd` matters: the step reads `packages/` to decide the
    matrix, so a run that cannot see that directory answers a question CI never asks."""
    assert BASH is not None
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "github_output"
        output.touch()
        script = "\n".join(
            [
                "set -euo pipefail",
                f'changed="{chr(10).join(changed)}"',
                filter_script(),
            ]
        )
        done = subprocess.run(
            [BASH, "-c", script],
            capture_output=True,
            text=True,
            check=False,
            cwd=cwd,
            env={"GITHUB_OUTPUT": str(output), "PATH": "/usr/bin:/bin"},
        )
        return done, output.read_text(encoding="utf-8")


def outputs(changed: list[str]) -> dict[str, str]:
    """Every `name=value` the step writes, verbatim, run against the real repository."""
    done, written_text = run_step(changed, ROOT)
    assert done.returncode == 0, f"the step itself failed:\n{done.stderr}"
    written: dict[str, str] = {}
    for line in written_text.splitlines():
        if "=" in line:
            name, _, value = line.partition("=")
            written[name] = value
    return written


def decide(changed: list[str]) -> dict[str, bool]:
    """The job decisions alone. The step writes one more output than there are jobs — `package-list`, the
    matrix — and it is not a decision."""
    return {
        name: value == "true"
        for name, value in outputs(changed).items()
        if value in ("true", "false")
    }


def matrix(changed: list[str]) -> list[str]:
    return json.loads(outputs(changed)["package-list"])


def test_the_step_runs_at_all_under_set_u() -> None:
    """The failure iteration 1 caught: `set -u` bringing down the job everything needs."""
    assert decide(["README.md"])


def test_a_documentation_change_runs_nothing() -> None:
    decisions = decide(["README.md", "docs/architecture.md"])
    assert not any(decisions.values()), decisions


class TestOneFileAtATime:
    def test_infra_runs_the_infra_job_and_nothing_else(self) -> None:
        decisions = decide(["infra/main.tf"])
        assert decisions["infra"]
        assert not decisions["workbench"]
        assert not decisions["terminal"]

    def test_bootstrap_counts_as_infra(self) -> None:
        """`infra/bootstrap/` is a separate root, and it was outside every check until now."""
        assert decide(["infra/bootstrap/main.tf"])["infra"]

    def test_the_dev_runner_runs_the_scripts_job(self) -> None:
        decisions = decide(["scripts/dev.py"])
        assert decisions["scripts"]
        assert not decisions["infra"]

    def test_the_archive_script_runs_openspec_as_well_as_scripts(self) -> None:
        """It is the shape the archive check enforces, so it is in both lists on purpose."""
        decisions = decide(["scripts/trim-openspec-archive.sh"])
        assert decisions["openspec"]
        assert decisions["scripts"]

    def test_a_module_runs_its_own_job(self) -> None:
        decisions = decide(["modules/workbench/agent/turn.py"])
        assert decisions["workbench"]
        assert not decisions["trading-mcp"]

    def test_the_archives_contract_reaches_the_terminal(self) -> None:
        """The terminal keeps generated types built from that schema, and `contract:check` only runs if its
        job does. The archive is a package of the workbench, so its job is the workbench's."""
        decisions = decide(["modules/workbench/market_data/contract.py"])
        assert decisions["workbench"]
        assert decisions["terminal"]
        assert not decisions["pocket"]

    def test_the_gateway_reaches_trading_mcp(self) -> None:
        """trading-mcp keeps a snapshot of the gateway's whole OpenAPI document."""
        decisions = decide(["modules/capital-gateway/capital_gateway/app.py"])
        assert decisions["capital-gateway"]
        assert decisions["trading-mcp"]

    def test_the_token_helper_reaches_the_agent_whose_image_takes_it(self) -> None:
        decisions = decide(["scripts/mcp_token.py"])
        assert decisions["claude-agent"]
        assert decisions["scripts"]

    def test_the_teams_surface_reaches_the_terminal(self) -> None:
        """`weekdays-on-the-shorter-rhythms` measured why the filter is the whole module: it touched only
        `recurrence.py`, whose docstring *is* a description in the schema."""
        decisions = decide(["modules/workbench/teams/recurrence.py"])
        assert decisions["workbench"]
        assert decisions["terminal"]

    @pytest.mark.parametrize("package", ["polymarket_data", "social_data"])
    def test_an_archives_contract_reaches_both_screens(self, package: str) -> None:
        """Both archives are packages of the workbench, so each one's `contract.py` and `openapi.py` run the
        workbench, the terminal (the workbench whole does) and the pocket, which reads only those two."""
        decisions = decide([f"modules/workbench/{package}/contract.py"])
        assert decisions["workbench"]
        assert decisions["terminal"]
        assert decisions["pocket"]
        shaping = decide([f"modules/workbench/{package}/openapi.py"])
        assert shaping["pocket"]

    @pytest.mark.parametrize("package", ["polymarket_data", "social_data"])
    def test_the_rest_of_an_archive_leaves_the_pocket_alone(self, package: str) -> None:
        """The other half of the pairing: an archive's own work is not the phone screen's."""
        decisions = decide([f"modules/workbench/{package}/ingest.py"])
        assert decisions["workbench"]
        assert not decisions["pocket"]

    def test_a_package_runs_every_module_that_takes_it(self) -> None:
        """The whole price of sharing source, paid in CI rather than in production."""
        decisions = decide(["packages/tc-runtime/tc_runtime/db.py"])
        assert decisions["packages"]
        assert decisions["workbench"]

    def test_tc_openai_reaches_only_its_consumer(self) -> None:
        """Two consumers became one when they became one module; the property this holds is the other half,
        that a package's edit must not run a module which does not take it."""
        decisions = decide(["packages/tc-openai/tc_openai/provider.py"])
        assert decisions["workbench"]
        assert not decisions["trading-mcp"]

    def test_tc_mcp_kit_reaches_everything_that_speaks_mcp(self) -> None:
        """trading-mcp and the workbench — one of them holds a database, which is why the old reason for this
        package existing apart from `tc-runtime` had to be rewritten twice."""
        decisions = decide(["packages/tc-mcp-kit/tc_mcp_kit/network_identity.py"])
        assert decisions["trading-mcp"]
        assert decisions["workbench"]
        assert not decisions["capital-gateway"]

    def test_tc_entra_auth_reaches_the_three_doors_it_stands_in(self) -> None:
        """The gateway, trading-mcp and the workbench each wear it as their outermost layer; a change to the token
        check that ran only one of them would be the invisible regression sharing source is paid for with."""
        decisions = decide(["packages/tc-entra-auth/tc_entra_auth/edge.py"])
        assert decisions["capital-gateway"]
        assert decisions["trading-mcp"]
        assert decisions["workbench"]


    def test_the_server_files_run_the_tests_that_read_them(self) -> None:
        assert decide(["deploy/Caddyfile"])["scripts"]

    def test_the_deploy_script_alone_asks_whether_it_is_installed(self) -> None:
        assert decide(["deploy/scripts/deploy.sh"])["deploy-script"]
        assert not decide(["deploy/docker-compose.yml", "deploy/scripts/backup.sh"])["deploy-script"]


def python_packages() -> list[str]:
    """What the matrix lists: every directory of `packages/` that is not the TypeScript kind (it has a `package.json`)."""
    return [p.name for p in (ROOT / "packages").iterdir() if p.is_dir() and not (p / "package.json").exists()]


class TestTheMatrixTheJobRuns:
    """`package-list` is the diff intersected with `packages/`. Neither half alone is right: the directory
    runs all three for a one-package edit, the diff hands the matrix a package the pull request deletes."""

    def test_one_package_edit_runs_that_package_alone(self) -> None:
        assert matrix(["packages/tc-openai/tc_openai/provider.py"]) == ["tc-openai"]

    def test_two_packages_run_both(self) -> None:
        assert sorted(
            matrix(
                [
                    "packages/tc-openai/tc_openai/provider.py",
                    "packages/tc-runtime/tc_runtime/db.py",
                ]
            )
        ) == ["tc-openai", "tc-runtime"]

    def test_a_package_the_diff_deletes_is_not_in_the_matrix(self) -> None:
        """The reason this is an intersection rather than the diff: no directory to run in."""
        assert "tc-gone" not in matrix(["packages/tc-gone/tc_gone/thing.py"])

    def test_a_new_package_cannot_merge_untested(self) -> None:
        """What the directory listing was there for, and it survives the narrowing: a
        package added by a pull request is in that pull request's diff by definition."""
        added = min(python_packages())
        assert matrix([f"packages/{added}/pyproject.toml"]) == [added]

    def test_the_workflow_itself_runs_every_package(self) -> None:
        """An empty intersection means `packages` fired on checks.yml rather than on a
        package, and a change to how the checks run has to be exercised by running them."""
        on_disk = sorted(python_packages())
        assert sorted(matrix([".github/workflows/checks.yml"])) == on_disk

    def test_a_name_that_would_break_the_matrix_stops_the_step(self, tmp_path: Path) -> None:
        """The guard's own failure mode, and why the loops read line by line: a directory name with a space
        survives to be refused instead of being split into two names that both look fine."""
        (tmp_path / "packages" / "tc-fine").mkdir(parents=True)
        (tmp_path / "packages" / "tc broken").mkdir()
        done, _ = run_step([".github/workflows/checks.yml"], tmp_path)
        assert done.returncode != 0
        assert "not matrix-safe" in done.stderr, done.stderr

    def test_the_guard_passes_the_names_this_repository_has(self, tmp_path: Path) -> None:
        """The other direction, so the test above is not passing on a step that refuses
        everything: the same tree without the bad name is accepted."""
        (tmp_path / "packages" / "tc-fine").mkdir(parents=True)
        (tmp_path / "packages" / "tc_also.fine").mkdir()
        done, _ = run_step([".github/workflows/checks.yml"], tmp_path)
        assert done.returncode == 0, done.stderr


def test_touching_the_workflow_runs_everything() -> None:
    """A change to how the checks run has to be exercised by running them."""
    decisions = decide([".github/workflows/checks.yml"])
    assert all(decisions.values()), {k: v for k, v in decisions.items() if not v}


class TestTheTypeScriptPackage:
    """`tc-chart` is source two JavaScript consumers take with `file:`; the Python `packages` job knows nothing about it."""

    def test_a_change_to_it_runs_the_terminal_and_no_python_package(self) -> None:
        decisions = decide(["packages/tc-chart/src/RayPrimitive.ts"])
        assert decisions["terminal"]
        assert not decisions["packages"]
        assert not decisions["workbench"]

    def test_it_is_never_in_the_matrix(self) -> None:
        assert "tc-chart" not in matrix(["packages/tc-runtime/tc_runtime/db.py", "packages/tc-chart/src/theme.ts"])
        assert "tc-chart" not in matrix([".github/workflows/checks.yml"])


class TestTheIphoneApp:
    def test_its_own_files_run_its_job_and_not_the_terminals(self) -> None:
        decisions = decide(["modules/ios/src/theme.ts"])
        assert decisions["ios"]
        assert not decisions["terminal"]

    def test_the_chart_package_and_the_workbench_reach_it_because_it_reads_both(self) -> None:
        assert decide(["packages/tc-chart/src/RayPrimitive.ts"])["ios"]
        assert decide(["modules/workbench/alerts/contract.py"])["ios"]

    def test_a_change_to_the_terminal_alone_leaves_it_alone(self) -> None:
        assert not decide(["modules/terminal/src/App.tsx"])["ios"]
