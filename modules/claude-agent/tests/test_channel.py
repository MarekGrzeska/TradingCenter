"""agent-claude-code: the chat channel's own decisions (`channel/relay.mjs`) are held by `node --test`; this runs it in the
module's suite, so CI's Python job sees it. `relay.mjs` imports nothing, so no `npm ci` is needed first."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

CHANNEL = Path(__file__).parents[1] / "channel"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_channels_own_tests_pass() -> None:
    result = subprocess.run(
        ["node", "--test", "relay.test.mjs"], cwd=CHANNEL, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
