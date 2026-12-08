"""A rule may start an automation: the third channel beside Telegram and push, with its own state on each fire.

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


def upgrade() -> None:
    op.execute("ALTER TABLE rules ADD COLUMN automation text")
    # Each input field of the automation as a template over the same slots the rule's message uses.
    op.execute("ALTER TABLE rules ADD COLUMN automation_input jsonb NOT NULL DEFAULT '{}'")
    op.execute("ALTER TABLE rules DROP CONSTRAINT rules_tell_somebody")
    op.execute(
        "ALTER TABLE rules ADD CONSTRAINT rules_tell_somebody "
        "CHECK (destination IS NOT NULL OR push_enabled OR automation IS NOT NULL)"
    )
    # Null on a fire whose rule starts nothing, as a null `push_state` is a fire that pushes nothing.
    op.execute("ALTER TABLE fires ADD COLUMN automation_state text")
    op.execute(
        "ALTER TABLE fires ADD CONSTRAINT fires_automation_state_is_known "
        "CHECK (automation_state IS NULL OR automation_state IN ('started', 'refused'))"
    )
    op.execute("ALTER TABLE fires ADD COLUMN automation_run_id bigint")
    op.execute("ALTER TABLE fires ADD COLUMN automation_reason text")
    # The input as filled when the rule went off, from the values its message was filled from.
    op.execute("ALTER TABLE fires ADD COLUMN automation_input jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE fires DROP COLUMN automation_input")
    op.execute("ALTER TABLE fires DROP COLUMN automation_reason")
    op.execute("ALTER TABLE fires DROP COLUMN automation_run_id")
    op.execute("ALTER TABLE fires DROP CONSTRAINT fires_automation_state_is_known")
    op.execute("ALTER TABLE fires DROP COLUMN automation_state")
    op.execute("DELETE FROM rules WHERE destination IS NULL AND NOT push_enabled")
    op.execute("ALTER TABLE rules DROP CONSTRAINT rules_tell_somebody")
    op.execute("ALTER TABLE rules ADD CONSTRAINT rules_tell_somebody CHECK (destination IS NOT NULL OR push_enabled)")
    op.execute("ALTER TABLE rules DROP COLUMN automation_input")
    op.execute("ALTER TABLE rules DROP COLUMN automation")
