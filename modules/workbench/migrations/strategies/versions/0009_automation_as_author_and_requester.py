"""An automation's run as the author of a revision and the requester of a run, with the run's number on both — what the
run's budget is counted from (`strategy-lab`, design 3).

Revision ID: 0009
Revises: 0008
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE strategy_revisions
            DROP CONSTRAINT strategy_revisions_author_check,
            ADD CONSTRAINT strategy_revisions_author_check CHECK (author IN ('operator', 'agent', 'automation')),
            ADD COLUMN automation_run_id bigint,
            ADD CONSTRAINT strategy_revisions_automation_run_named
                CHECK ((author = 'automation') = (automation_run_id IS NOT NULL))
        """
    )
    op.execute(
        """
        ALTER TABLE runs
            DROP CONSTRAINT runs_requested_by_check,
            ADD CONSTRAINT runs_requested_by_check CHECK (requested_by IN ('operator', 'agent', 'automation')),
            ADD COLUMN automation_run_id bigint,
            ADD CONSTRAINT runs_automation_run_named
                CHECK ((requested_by = 'automation') = (automation_run_id IS NOT NULL))
        """
    )
    op.execute(
        "CREATE INDEX strategy_revisions_by_automation_run ON strategy_revisions (automation_run_id) "
        "WHERE automation_run_id IS NOT NULL"
    )
    op.execute("CREATE INDEX runs_by_automation_run ON runs (automation_run_id) WHERE automation_run_id IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX runs_by_automation_run")
    op.execute("DROP INDEX strategy_revisions_by_automation_run")
    op.execute(
        """
        ALTER TABLE runs
            DROP CONSTRAINT runs_automation_run_named,
            DROP COLUMN automation_run_id,
            DROP CONSTRAINT runs_requested_by_check,
            ADD CONSTRAINT runs_requested_by_check CHECK (requested_by IN ('operator', 'agent'))
        """
    )
    op.execute(
        """
        ALTER TABLE strategy_revisions
            DROP CONSTRAINT strategy_revisions_automation_run_named,
            DROP COLUMN automation_run_id,
            DROP CONSTRAINT strategy_revisions_author_check,
            ADD CONSTRAINT strategy_revisions_author_check CHECK (author IN ('operator', 'agent'))
        """
    )
