"""Who wrote a rule last — the operator on a screen or an agent through a tool — and the last number a value rule read.

Only adds, so the image before this one still runs on the schema after it. Every rule written before was written by
the operator, which is what the default says of it.

Revision ID: 0007
Revises: 0006
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE rules ADD COLUMN updated_by text NOT NULL DEFAULT 'operator'")
    op.execute("ALTER TABLE rules ADD CONSTRAINT rules_authors CHECK (created_by IN ('operator', 'agent') AND updated_by IN ('operator', 'agent'))")
    op.execute("ALTER TABLE rules ADD COLUMN last_value double precision")
    op.execute("ALTER TABLE rules ADD COLUMN last_value_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE rules DROP COLUMN last_value_at")
    op.execute("ALTER TABLE rules DROP COLUMN last_value")
    op.execute("ALTER TABLE rules DROP CONSTRAINT rules_authors")
    op.execute("ALTER TABLE rules DROP COLUMN updated_by")
