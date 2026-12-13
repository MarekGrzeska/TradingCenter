"""A strategy's labels — one group, one status, up to twelve tags — and where it came from, all on its row and outside the
document, so changing a label is neither a revision nor a trial (`strategy-groups-and-labels`, design D1).

The origin of a strategy saved before this is the author of its first revision: nothing else was recorded. `origin` keeps
its default only so the previous image, which inserts without it, still runs after a rollback; every writer here names it.

Revision ID: 0008
Revises: 0007
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("new", "research", "watch", "candidate", "demo", "live", "rejected")


def upgrade() -> None:
    statuses = ", ".join(f"'{s}'" for s in STATUSES)
    op.execute(
        f"""
        ALTER TABLE strategies
            ADD COLUMN label_group text CHECK (label_group IS NULL OR char_length(label_group) BETWEEN 1 AND 60),
            ADD COLUMN status text NOT NULL DEFAULT 'new' CHECK (status IN ({statuses})),
            ADD COLUMN tags text[] NOT NULL DEFAULT '{{}}' CHECK (cardinality(tags) <= 12),
            ADD COLUMN origin text NOT NULL DEFAULT 'operator' CHECK (origin IN ('operator', 'agent', 'automation')),
            ADD COLUMN origin_automation text,
            ADD COLUMN origin_run_id bigint,
            ADD CONSTRAINT strategies_origin_automation_named CHECK (
                (origin = 'automation' AND origin_automation IS NOT NULL AND origin_run_id IS NOT NULL)
                OR (origin <> 'automation' AND origin_automation IS NULL AND origin_run_id IS NULL)
            )
        """
    )
    op.execute(
        """
        UPDATE strategies s SET origin = r.author
        FROM strategy_revisions r WHERE r.strategy_id = s.id AND r.n = 1
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE strategies
            DROP CONSTRAINT strategies_origin_automation_named,
            DROP COLUMN origin_run_id,
            DROP COLUMN origin_automation,
            DROP COLUMN origin,
            DROP COLUMN tags,
            DROP COLUMN status,
            DROP COLUMN label_group
        """
    )
