"""What the package's clock needs to remember: each scheduled time it handled, and when the runner last asked for work.

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE automations ADD COLUMN description text NOT NULL DEFAULT ''")
    # The daily ceiling counts the runs queued since midnight in Warsaw.
    op.execute("CREATE INDEX runs_by_day ON runs (queued_at)")
    # The key is what makes a scheduled time give at most one run, however often the clock looks at it.
    op.execute(
        """
        CREATE TABLE schedule_slots (
            automation_id  bigint NOT NULL REFERENCES automations (id) ON DELETE CASCADE,
            slot           timestamptz NOT NULL,
            outcome        text NOT NULL CHECK (outcome IN ('started', 'skipped', 'refused')),
            run_id         bigint REFERENCES runs (id) ON DELETE SET NULL,
            reason         text,
            handled_at     timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (automation_id, slot)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE runner_state (
            id             smallint PRIMARY KEY CHECK (id = 1),
            last_claim_at  timestamptz NOT NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE runner_state, schedule_slots")
    op.execute("DROP INDEX runs_by_day")
    op.execute("ALTER TABLE automations DROP COLUMN description")
