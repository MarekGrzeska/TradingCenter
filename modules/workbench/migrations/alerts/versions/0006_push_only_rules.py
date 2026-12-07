"""A rule may tell through push alone: the Telegram recipient becomes optional, and a rule with no way to tell anyone is
refused by the database as well as by the form — it would be a rule that is always quiet and looks calm.

Only loosens: every row the image before this one wrote still satisfies the check.

Revision ID: 0006
Revises: 0005
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE rules ALTER COLUMN destination DROP NOT NULL")
    op.execute("ALTER TABLE rules ADD CONSTRAINT rules_tell_somebody CHECK (destination IS NOT NULL OR push_enabled)")


def downgrade() -> None:
    op.execute("DELETE FROM rules WHERE destination IS NULL")
    op.execute("ALTER TABLE rules DROP CONSTRAINT rules_tell_somebody")
    op.execute("ALTER TABLE rules ALTER COLUMN destination SET NOT NULL")
