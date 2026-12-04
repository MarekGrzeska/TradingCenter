"""Push to the operator's phone: the devices it goes to, a rule's switch for it, and what became of it per fire.

Only adds, so the image before this one still runs on the schema after it. A fire written before has no push at all,
which is a null `push_state`, not a failed one.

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
    op.execute(
        """
        CREATE TABLE devices (
            id               bigserial PRIMARY KEY,
            token            text NOT NULL UNIQUE,
            environment      text NOT NULL,
            app_version      text NOT NULL,
            last_seen_at     timestamptz NOT NULL DEFAULT now(),
            disabled_at      timestamptz,
            disabled_reason  text,
            created_at       timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT devices_environment_is_known CHECK (environment IN ('sandbox', 'production'))
        )
        """
    )
    op.execute("ALTER TABLE rules ADD COLUMN push_enabled boolean NOT NULL DEFAULT false")
    # Null: the rule had no push when it fired. The two states a fire still waits in are told apart from a final one.
    op.execute("ALTER TABLE fires ADD COLUMN push_state text")
    op.execute("ALTER TABLE fires ADD COLUMN push_reason text")
    op.execute(
        "ALTER TABLE fires ADD CONSTRAINT fires_push_state_is_known "
        "CHECK (push_state IS NULL OR push_state IN ('pending', 'delivered', 'failed', 'undeliverable'))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE fires DROP CONSTRAINT fires_push_state_is_known")
    op.execute("ALTER TABLE fires DROP COLUMN push_reason")
    op.execute("ALTER TABLE fires DROP COLUMN push_state")
    op.execute("ALTER TABLE rules DROP COLUMN push_enabled")
    op.execute("DROP TABLE devices")
