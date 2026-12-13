"""Is the deploy script this commit carries the one the server runs? The deploy key's forced command is
`/opt/tradingcenter/bin/deploy`, a copy only Ansible installs; the workflow's `sync` never replaces it, and must not —
a key that can rewrite its own forced command may run anything. So a change to `deploy/scripts/deploy.sh` has to be
installed on the server by hand before the merge, and this check asks for the proof: the line
`sudo sha256sum /opt/tradingcenter/bin/deploy` prints, pasted into the pull request's description. On 2026-12-13 the old
script ran against the new Compose file and the release failed."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass

SCRIPT = "deploy/scripts/deploy.sh"
INSTALLED = "/opt/tradingcenter/bin/deploy"
INSTALL = (
    f"install -o deploy -g deploy -m 0750 deploy.sh {INSTALLED}  "
    "(or the Ansible play, deploy/ansible/site.yml)"
)
# What `sha256sum` prints: the digest, whitespace (two spaces, or ` *` in binary mode), the path.
_CONFIRMATION = re.compile(r"\b([0-9a-fA-F]{64})\s+\*?" + re.escape(INSTALLED) + r"(?![\w/.-])")


@dataclass(frozen=True)
class Decision:
    ok: bool
    reason: str


def confirmed_digests(text: str) -> set[str]:
    return {match.lower() for match in _CONFIRMATION.findall(text)}


def decide(*, changed: bool, digest: str | None, descriptions: Sequence[str]) -> Decision:
    if not changed:
        return Decision(True, f"{SCRIPT} did not change")
    if digest is None:
        return Decision(
            False,
            f"{SCRIPT} is gone, and it is the deploy key's forced command: retire it on the server "
            "(Ansible) before merging, then dispatch deploy-vps by hand.",
        )
    if not descriptions:
        return Decision(
            False,
            f"{SCRIPT} changed and no pull request describes this commit, so nothing confirms it is installed "
            f"as {INSTALLED}. Install it on the server, then run deploy-vps by hand (workflow_dispatch).",
        )
    found = set().union(*(confirmed_digests(d) for d in descriptions))
    if digest in found:
        return Decision(True, f"{INSTALLED} on the server is this commit's {SCRIPT} (sha256 {digest})")
    how = (
        f"Install it first: {INSTALL}. Then paste the output of `sudo sha256sum {INSTALLED}` into the pull "
        "request's description and re-run this job."
    )
    if found:
        return Decision(
            False,
            f"the description confirms sha256 {', '.join(sorted(found))}, but this commit's {SCRIPT} is "
            f"{digest}: the script changed after it was installed. {how}",
        )
    return Decision(
        False,
        f"{SCRIPT} changed (sha256 {digest}), and the deploy key runs the copy at {INSTALLED}, which no deploy "
        f"replaces. {how}",
    )


def _git(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], check=False, capture_output=True)


def _changed(base: str, head: str) -> bool:
    # `--quiet` exits 1 when there is a difference — that is the answer, not a failure.
    done = _git("diff", "--quiet", base, head, "--", SCRIPT)
    if done.returncode not in (0, 1):
        raise SystemExit(f"git diff {base} {head} failed: {done.stderr.decode()}")
    return done.returncode == 1


def _digest(head: str) -> str | None:
    done = _git("show", f"{head}:{SCRIPT}")
    return hashlib.sha256(done.stdout).hexdigest() if done.returncode == 0 else None


def _gh_api(path: str) -> object:
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def _descriptions(repo: str, pull_request: str, head: str) -> list[str]:
    """Read through the API rather than from the event: a re-run replays the event as it was, before the edit."""
    if pull_request:
        found = _gh_api(f"repos/{repo}/pulls/{pull_request}")
        pulls = [found] if isinstance(found, dict) else []
    else:
        found = _gh_api(f"repos/{repo}/commits/{head}/pulls")
        pulls = found if isinstance(found, list) else []
    return [str(p.get("body") or "") for p in pulls if isinstance(p, dict)]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="the commit the diff starts from")
    parser.add_argument("--head", required=True, help="the commit checked")
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument(
        "--pull-request", default="", help="its number on a pull_request event; empty on a push"
    )
    args = parser.parse_args(argv)

    changed = _changed(args.base, args.head)
    digest = _digest(args.head) if changed else None
    descriptions = _descriptions(args.repo, args.pull_request, args.head) if changed else []
    decision = decide(changed=changed, digest=digest, descriptions=descriptions)
    print(decision.reason if decision.ok else f"::error title=deploy script not installed::{decision.reason}")
    return 0 if decision.ok else 1


if __name__ == "__main__":
    sys.exit(main())
