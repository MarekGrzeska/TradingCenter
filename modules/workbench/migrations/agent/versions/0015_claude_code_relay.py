"""Adds `relay` to `messages` — whether an operator's message sent to Claude Code on the server is waiting for its
channel, was handed to it, or was withdrawn. `NULL` on every message that never went that way, which is all of them
before this revision.

Revision ID: 0015
Revises: 0014
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("relay", sa.Text(), nullable=True))
    op.create_check_constraint(
        "messages_relay_known",
        "messages",
        "relay IS NULL OR (role = 'operator' AND relay IN ('pending', 'delivered', 'expired'))",
    )
    # The channel's long wait reads only this: a handful of rows at most, out of every message ever written.
    op.create_index(
        "ix_messages_relay_pending",
        "messages",
        ["id"],
        postgresql_where=sa.text("relay = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("ix_messages_relay_pending", table_name="messages")
    op.drop_constraint("messages_relay_known", "messages", type_="check")
    op.drop_column("messages", "relay")
