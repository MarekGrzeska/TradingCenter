"""A fire outlives its rule: it keeps the rule's name and the place it points at, and deleting the rule no longer deletes it.

Revision ID: 0010
Revises: 0009
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any
from urllib.parse import quote

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _json(value: Any) -> dict[str, Any]:
    loaded = json.loads(value) if isinstance(value, str) else value
    return loaded if isinstance(loaded, dict) else {}


def _target(arguments: dict[str, Any], attributes: dict[str, Any]) -> str | None:
    """`alerts.push.target_of` as it stands at this revision; a migration does not import the code that moves on after it."""
    artifact = attributes.get("artifact_id")
    if isinstance(artifact, int) and not isinstance(artifact, bool):
        return f"tradingcenter://artifacts/{artifact}"
    instrument = arguments.get("symbol") or arguments.get("epic")
    if not instrument:
        named = attributes.get("instruments")
        instrument = named[0] if isinstance(named, list) and named else None
    if not isinstance(instrument, str) or not instrument:
        return None
    interval = arguments.get("resolution") or arguments.get("interval")
    query = f"?interval={quote(interval)}" if isinstance(interval, str) and interval else ""
    return f"tradingcenter://chart/{quote(instrument)}{query}"


def upgrade() -> None:
    op.execute("ALTER TABLE fires ADD COLUMN rule_name text, ADD COLUMN target text")
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT f.id, r.name, r.arguments, e.attributes
              FROM fires f JOIN rules r ON r.id = f.rule_id LEFT JOIN events e ON e.id = f.event_id
            """
        )
    ).fetchall()
    for fire_id, name, arguments, attributes in rows:
        bind.execute(
            sa.text("UPDATE fires SET rule_name = :name, target = :target WHERE id = :id"),
            {"id": fire_id, "name": name, "target": _target(_json(arguments), _json(attributes))},
        )
    op.execute("ALTER TABLE fires ALTER COLUMN rule_name SET NOT NULL")
    op.execute("ALTER TABLE fires ALTER COLUMN rule_id DROP NOT NULL")
    op.execute("ALTER TABLE fires DROP CONSTRAINT fires_rule_id_fkey")
    op.execute("ALTER TABLE fires ADD CONSTRAINT fires_rule_id_fkey FOREIGN KEY (rule_id) REFERENCES rules (id) ON DELETE SET NULL")


def downgrade() -> None:
    op.execute("DELETE FROM fires WHERE rule_id IS NULL")
    op.execute("ALTER TABLE fires DROP CONSTRAINT fires_rule_id_fkey")
    op.execute("ALTER TABLE fires ADD CONSTRAINT fires_rule_id_fkey FOREIGN KEY (rule_id) REFERENCES rules (id) ON DELETE CASCADE")
    op.execute("ALTER TABLE fires ALTER COLUMN rule_id SET NOT NULL")
    op.execute("ALTER TABLE fires DROP COLUMN target, DROP COLUMN rule_name")
