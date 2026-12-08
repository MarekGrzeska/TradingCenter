"""The marker that a finished run was handed to the alerts package, set only once the package accepted it.

Revision ID: 0003
Revises: 0002
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE runs ADD COLUMN announced_at timestamptz")
    # Runs that ended before there was anything to tell are not news now.
    op.execute("UPDATE runs SET announced_at = finished_at WHERE finished_at IS NOT NULL")
    # The announcer's sweep reads only what is still to be told.
    op.execute(
        """
        CREATE INDEX runs_untold ON runs (finished_at)
        WHERE announced_at IS NULL AND status IN ('completed', 'failed', 'cancelled', 'expired')
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX runs_untold")
    op.execute("ALTER TABLE runs DROP COLUMN announced_at")
