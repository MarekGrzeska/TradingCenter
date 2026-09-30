"""Where each headline's whole article stands: waiting, fetched, given up on, or not something this source can give.

Revision ID: 0005
Revises: 0004
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Rows that exist are `pending` and the loop settles them at start; metadata-only defaults, no table rewrite.
    op.execute(
        """
        ALTER TABLE news_items
            ADD COLUMN body_status   text NOT NULL DEFAULT 'pending'
                CHECK (body_status IN ('pending', 'fetched', 'failed', 'not_applicable')),
            ADD COLUMN body_source   text CHECK (body_source IN ('feed', 'api', 'page')),
            ADD COLUMN body_reason   text,
            ADD COLUMN body_attempts integer NOT NULL DEFAULT 0,
            ADD COLUMN body_next_at  timestamptz
        """
    )
    # The body loop's only question, asked every 30 s: the pending set is small, so is the index.
    op.execute(
        "CREATE INDEX news_items_body_pending_idx ON news_items (body_next_at)"
        " WHERE body_status = 'pending'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX news_items_body_pending_idx")
    op.execute(
        """
        ALTER TABLE news_items
            DROP COLUMN body_next_at, DROP COLUMN body_attempts, DROP COLUMN body_reason,
            DROP COLUMN body_source, DROP COLUMN body_status
        """
    )
