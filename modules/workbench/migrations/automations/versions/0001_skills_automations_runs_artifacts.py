"""Skills and their immutable revisions, automations, their runs, and the artifacts a run or the operator's agent saved.

Revision ID: 0001
Revises:
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE skills (
            id           bigserial PRIMARY KEY,
            name         text NOT NULL UNIQUE,
            description  text NOT NULL,
            created_at   timestamptz NOT NULL DEFAULT now(),
            updated_at   timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # A revision is never updated; the next save is the next row. `content_hash` is what tells a save with nothing
    # changed from a new revision.
    op.execute(
        """
        CREATE TABLE skill_revisions (
            skill_id      bigint NOT NULL REFERENCES skills (id) ON DELETE CASCADE,
            n             integer NOT NULL CHECK (n >= 1),
            skill_md      text NOT NULL,
            content_hash  text NOT NULL,
            size_bytes    integer NOT NULL,
            author        text NOT NULL CHECK (author IN ('operator', 'agent')),
            created_at    timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (skill_id, n)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE skill_files (
            skill_id  bigint NOT NULL,
            n         integer NOT NULL,
            path      text NOT NULL,
            content   text NOT NULL,
            PRIMARY KEY (skill_id, n, path),
            FOREIGN KEY (skill_id, n) REFERENCES skill_revisions (skill_id, n) ON DELETE CASCADE
        )
        """
    )
    # By the skill's name, not a revision: a run takes the newest one when it is claimed. The key refuses deleting a
    # skill an automation still names, behind the store's refusal that names them.
    op.execute(
        """
        CREATE TABLE automations (
            id                 bigserial PRIMARY KEY,
            name               text NOT NULL UNIQUE,
            skill_name         text NOT NULL REFERENCES skills (name) ON UPDATE CASCADE ON DELETE RESTRICT,
            input_schema       jsonb NOT NULL DEFAULT '{}',
            input_defaults     jsonb NOT NULL DEFAULT '{}',
            tools              text[] NOT NULL DEFAULT '{}',
            timeout_minutes    integer NOT NULL DEFAULT 20 CHECK (timeout_minutes >= 1),
            max_delay_minutes  integer NOT NULL DEFAULT 120 CHECK (max_delay_minutes >= 1),
            schedule           jsonb,
            enabled            boolean NOT NULL DEFAULT true,
            created_at         timestamptz NOT NULL DEFAULT now(),
            updated_at         timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # The skill's name and revision are copied, not referenced: a run outlives the skill it used.
    op.execute(
        """
        CREATE TABLE runs (
            id               bigserial PRIMARY KEY,
            automation_id    bigint REFERENCES automations (id) ON DELETE SET NULL,
            automation_name  text NOT NULL,
            input            jsonb NOT NULL DEFAULT '{}',
            source           text NOT NULL CHECK (source IN ('operator', 'schedule', 'alert')),
            source_key       text NOT NULL UNIQUE,
            status           text NOT NULL DEFAULT 'queued'
                             CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled', 'expired')),
            reason           text,
            skill_name       text,
            skill_revision   integer,
            summary          text,
            result           jsonb,
            queued_at        timestamptz NOT NULL DEFAULT now(),
            started_at       timestamptz,
            finished_at      timestamptz
        )
        """
    )
    op.execute("CREATE INDEX runs_by_automation ON runs (automation_id, id DESC)")
    op.execute("CREATE INDEX runs_waiting ON runs (id) WHERE status IN ('queued', 'running')")

    # The description a list reads; the body is a table of its own so a list never reads one.
    op.execute(
        """
        CREATE TABLE artifacts (
            id              bigserial PRIMARY KEY,
            title           text NOT NULL,
            kind            text NOT NULL CHECK (kind IN ('html', 'markdown')),
            collection      text NOT NULL,
            summary         text NOT NULL DEFAULT '',
            source_url      text,
            symbol          text,
            chart_drawings  jsonb,
            author          text NOT NULL CHECK (author IN ('run', 'agent', 'operator')),
            run_id          bigint REFERENCES runs (id) ON DELETE SET NULL,
            size_bytes      integer NOT NULL,
            created_at      timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # Newest first, whole or one collection: the only two orders a screen or the next run asks for.
    op.execute("CREATE INDEX artifacts_by_collection ON artifacts (collection, id DESC)")
    op.execute("CREATE INDEX artifacts_by_run ON artifacts (run_id) WHERE run_id IS NOT NULL")
    op.execute(
        """
        CREATE TABLE artifact_bodies (
            artifact_id  bigint PRIMARY KEY REFERENCES artifacts (id) ON DELETE CASCADE,
            body         text NOT NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE artifact_bodies, artifacts, runs, automations, skill_files, skill_revisions, skills")
