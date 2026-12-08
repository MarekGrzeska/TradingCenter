"""The two facts `tc-runtime` cannot know about this package: where its migrations live, and which advisory-lock key
they take."""

from __future__ import annotations

from pathlib import Path

# `automations/` and `migrations/` are siblings — in the repository and in the image (`Dockerfile` copies both).
MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations" / "automations"

# The next free number after the strategies' 8130.
MIGRATION_LOCK_KEY = 8140
