"""Seeds `"v14"`: the newest seed with a paragraph on a strategy's labels — set them only when the operator asks, and name
a group from the ones already in use, so one subject keeps one name.

Built from the newest row rather than retyped, and only when that row is itself a seed (`prompt_seed`).

Revision ID: 0018
Revises: 0017
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from agent.prompt_seed import seed_prompt

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

_SEED_VERSION = "v14"

_BEFORE = "You do not give investment advice or trade recommendations"

_LABELS_PARAGRAPH = (
    "A strategy carries labels beside its document: one group, a status (new, research, watch, candidate, demo, live, "
    "rejected) and tags. Set them with label_strategy only when the operator asks — a label is neither a revision nor a "
    "trial, and a status starts nothing. Before naming a group, read the groups in use from list_strategies and take "
    "the one that fits rather than coining a second name for the same subject; list_strategies also narrows by group, "
    "status, tag, origin, instrument and name, so read only what the question needs.\n"
    "\n"
)


def _with_paragraph(body: str) -> str:
    at = body.find(_BEFORE)
    return body + "\n" + _LABELS_PARAGRAPH if at < 0 else body[:at] + _LABELS_PARAGRAPH + body[at:]


def upgrade() -> None:
    connection = op.get_bind()
    newest = connection.execute(
        sa.text(
            "SELECT with_tools_body, without_tools_body, source FROM prompt_revisions ORDER BY id DESC LIMIT 1"
        )
    ).first()
    if newest is None or newest.source != "seed":
        log.info("agent prompt: the operator wrote the newest revision, so %s is not seeded", _SEED_VERSION)
        return
    seed_prompt(
        connection,
        version=_SEED_VERSION,
        with_tools=_with_paragraph(newest.with_tools_body),
        without_tools=_with_paragraph(newest.without_tools_body),
    )


def downgrade() -> None:
    # Only this row — see `0005`/`0006` for why not more.
    op.execute(sa.text("DELETE FROM prompt_revisions WHERE version = :v AND source = 'seed'").bindparams(v=_SEED_VERSION))
