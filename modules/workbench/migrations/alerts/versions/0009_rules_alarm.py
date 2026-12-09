"""A rule's push may ring as an alarm: time-sensitive, the app's alarm sound, and an AlarmKit alarm on the phone.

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
    op.execute("ALTER TABLE rules ADD COLUMN alarm boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE rules ADD CONSTRAINT rules_alarm_needs_push CHECK (NOT alarm OR push_enabled)")


def downgrade() -> None:
    op.execute("ALTER TABLE rules DROP CONSTRAINT rules_alarm_needs_push")
    op.execute("ALTER TABLE rules DROP COLUMN alarm")
