"""Adds the `span` drawing — a stretch of time with no price — and a `note` on every drawing, and seeds `"v13"`, whose
drawings paragraph names four shapes, the note and `annotate`.

`price_a` loses `NOT NULL` because a span has no price; every priced shape gets it back in its own `CHECK`. A zone's
`price_b > price_a` alone would not do: a comparison with NULL passes a `CHECK`.

Revision ID: 0017
Revises: 0016
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from agent.prompt_seed import seed_prompt

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

_SEED_VERSION = "v13"

_THREE_SHAPES = (
    "A drawing is one of three shapes: a "
    "`level` (a `price`, optionally from a moment), a `zone` (a `top` and `bottom` "
    "price, optionally from and to a moment), or a `trendline` (two points, each a "
    "moment and a price)."
)
_FOUR_SHAPES = (
    "A drawing is one of four shapes: a "
    "`level` (a `price`, optionally from a moment), a `zone` (a `top` and `bottom` "
    "price, optionally from and to a moment), a `trendline` (two points, each a "
    "moment and a price), or a `span` (a `start` and optionally an `end`, with no price — a "
    "decision day, a data release; without an `end` it is a single moment). Any drawing may "
    "carry a `note`: Markdown saying why it stands there — the reading against the consensus, "
    "what the statement said — which the operator opens by clicking the drawing. Keep the "
    "`label` a short caption and put the rest in the note. `annotate` writes, replaces or "
    "(with an empty note) takes away the note of a drawing that already stands, keeping its "
    "id: use it rather than removing and redrawing, because an alert rule may point at that id."
)
# Only when the newest seed does not carry the sentence above, which a later seed may have reworded.
_SPANS_PARAGRAPH = _FOUR_SHAPES + "\n\n"
_BEFORE = "You do not give investment advice or trade recommendations"


def _with_spans(body: str) -> str:
    if _THREE_SHAPES in body:
        return body.replace(_THREE_SHAPES, _FOUR_SHAPES)
    at = body.find(_BEFORE)
    return body + "\n" + _SPANS_PARAGRAPH if at < 0 else body[:at] + _SPANS_PARAGRAPH + body[at:]


def _replace_check(name: str, condition: str) -> None:
    op.drop_constraint(name, "chart_drawings", type_="check")
    op.create_check_constraint(name, "chart_drawings", condition)


def upgrade() -> None:
    op.add_column("chart_drawings", sa.Column("note", sa.Text(), nullable=True))
    op.create_check_constraint(
        "chart_drawings_note_length", "chart_drawings", "note IS NULL OR char_length(note) <= 4000"
    )
    op.alter_column("chart_drawings", "price_a", nullable=True)
    _replace_check("chart_drawings_kind_valid", "kind IN ('level', 'zone', 'trendline', 'span')")
    _replace_check(
        "chart_drawings_price_positive",
        "(price_a IS NULL OR price_a > 0) AND (price_b IS NULL OR price_b > 0)",
    )
    _replace_check(
        "chart_drawings_level_shape",
        "kind <> 'level' OR (price_a IS NOT NULL AND time_b IS NULL AND price_b IS NULL)",
    )
    _replace_check(
        "chart_drawings_zone_shape",
        "kind <> 'zone' OR (price_a IS NOT NULL AND price_b IS NOT NULL AND price_b > price_a)",
    )
    _replace_check(
        "chart_drawings_trendline_shape",
        "kind <> 'trendline' OR ("
        "time_a IS NOT NULL AND time_b IS NOT NULL AND time_b > time_a "
        "AND price_a IS NOT NULL AND price_b IS NOT NULL"
        ")",
    )
    op.create_check_constraint(
        "chart_drawings_span_shape",
        "chart_drawings",
        "kind <> 'span' OR ("
        "time_a IS NOT NULL AND price_a IS NULL AND price_b IS NULL "
        "AND (time_b IS NULL OR time_b > time_a)"
        ")",
    )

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
        with_tools=_with_spans(newest.with_tools_body),
        without_tools=_with_spans(newest.without_tools_body),
    )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM prompt_revisions WHERE version = :v AND source = 'seed'").bindparams(v=_SEED_VERSION))
    # A span cannot be written back into a table that requires a price, so it goes; nothing else is lost but notes.
    op.execute(sa.text("DELETE FROM chart_drawings WHERE kind = 'span'"))
    op.drop_constraint("chart_drawings_span_shape", "chart_drawings", type_="check")
    _replace_check(
        "chart_drawings_trendline_shape",
        "kind <> 'trendline' OR ("
        "time_a IS NOT NULL AND time_b IS NOT NULL AND time_b > time_a "
        "AND price_b IS NOT NULL"
        ")",
    )
    _replace_check(
        "chart_drawings_zone_shape", "kind <> 'zone' OR (price_b IS NOT NULL AND price_b > price_a)"
    )
    _replace_check(
        "chart_drawings_level_shape", "kind <> 'level' OR (time_b IS NULL AND price_b IS NULL)"
    )
    _replace_check(
        "chart_drawings_price_positive", "price_a > 0 AND (price_b IS NULL OR price_b > 0)"
    )
    _replace_check("chart_drawings_kind_valid", "kind IN ('level', 'zone', 'trendline')")
    op.alter_column("chart_drawings", "price_a", nullable=False)
    op.drop_constraint("chart_drawings_note_length", "chart_drawings", type_="check")
    op.drop_column("chart_drawings", "note")
