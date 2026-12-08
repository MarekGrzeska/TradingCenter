"""Who wrote a headline, as the feed says, and the marker that a headline from an announcing feed was handed to the
alerts package.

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
    # Empty, not null, for the reason `content` is: most feeds name nobody. Metadata-only on PostgreSQL 11+.
    op.execute("ALTER TABLE news_items ADD COLUMN author text NOT NULL DEFAULT ''")
    # Set when the headline was stored, from its feed's flag: only a few feeds announce, and a headline of one that does
    # not is never a candidate.
    op.execute("ALTER TABLE news_items ADD COLUMN to_announce boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE news_items ADD COLUMN announced_at timestamptz")
    # What the announcing pass asks every round: only the headlines still to be told, a handful at most.
    op.execute(
        """
        CREATE INDEX news_items_to_announce_idx ON news_items (first_seen_at)
        WHERE to_announce AND announced_at IS NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX news_items_to_announce_idx")
    op.execute("ALTER TABLE news_items DROP COLUMN announced_at")
    op.execute("ALTER TABLE news_items DROP COLUMN to_announce")
    op.execute("ALTER TABLE news_items DROP COLUMN author")
