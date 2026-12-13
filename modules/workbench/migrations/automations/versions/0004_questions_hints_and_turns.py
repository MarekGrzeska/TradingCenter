"""Questions a run leaves the operator, the operator's hints, and the run's turn limit.

A question and a hint are taken by the run that reads them (`taken_by_run`) and kept from the next run only once that
run completed (`delivered`); a run that ends otherwise lets them go. Expiry is not stored: it is the question's age.

Revision ID: 0004
Revises: 0003
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE automations ADD COLUMN max_turns integer NOT NULL DEFAULT 80 CHECK (max_turns BETWEEN 1 AND 400)"
    )
    # The profile and the limit as they were when the run was claimed: a tool removed from the automation afterwards does
    # not change what the running process was given, and a check of a tool call reads this, not the automation.
    op.execute("ALTER TABLE runs ADD COLUMN tools text[]")
    op.execute("ALTER TABLE runs ADD COLUMN max_turns integer")

    # By name as well as by id: a deleted automation's questions stay readable under its name.
    op.execute(
        """
        CREATE TABLE questions (
            id              bigserial PRIMARY KEY,
            automation_id   bigint REFERENCES automations (id) ON DELETE SET NULL,
            automation_name text NOT NULL,
            run_id          bigint NOT NULL REFERENCES runs (id),
            text            text NOT NULL,
            options         text[] NOT NULL DEFAULT '{}',
            default_answer  text NOT NULL,
            state           text NOT NULL DEFAULT 'open'
                            CHECK (state IN ('open', 'answered', 'skipped', 'withdrawn')),
            answer_option   integer,
            answer_text     text,
            answered_at     timestamptz,
            answered_via    text CHECK (answered_via IN ('terminal', 'ios', 'conversation', 'tools')),
            taken_by_run    bigint REFERENCES runs (id),
            delivered       boolean NOT NULL DEFAULT false,
            created_at      timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX questions_by_automation ON questions (automation_name, id DESC)")
    op.execute("CREATE INDEX questions_by_run ON questions (run_id)")
    # What a run's read and the list's counter look at: the questions not yet delivered, a handful per automation.
    op.execute("CREATE INDEX questions_pending ON questions (automation_name) WHERE NOT delivered AND state <> 'withdrawn'")
    op.execute("CREATE INDEX questions_taken ON questions (taken_by_run) WHERE taken_by_run IS NOT NULL AND NOT delivered")

    op.execute(
        """
        CREATE TABLE hints (
            id              bigserial PRIMARY KEY,
            automation_id   bigint NOT NULL REFERENCES automations (id) ON DELETE CASCADE,
            text            text NOT NULL,
            given_via       text NOT NULL CHECK (given_via IN ('terminal', 'ios', 'conversation', 'tools')),
            taken_by_run    bigint REFERENCES runs (id),
            delivered       boolean NOT NULL DEFAULT false,
            created_at      timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX hints_pending ON hints (automation_id) WHERE NOT delivered")
    op.execute("CREATE INDEX hints_taken ON hints (taken_by_run) WHERE taken_by_run IS NOT NULL AND NOT delivered")


def downgrade() -> None:
    op.execute("DROP TABLE hints, questions")
    op.execute("ALTER TABLE runs DROP COLUMN max_turns, DROP COLUMN tools")
    op.execute("ALTER TABLE automations DROP COLUMN max_turns")
