"""`chart_drawings`: the four-column geometry, one `CHECK` per shape, and the round trip through the
store's three domain classes."""

from __future__ import annotations

from datetime import UTC, datetime

import asyncpg
import pytest

from agent import store
from agent.models import ChartLevel, ChartSpan, ChartTrendline, ChartTrendlinePoint, ChartZone

pytestmark = pytest.mark.db


async def _session(db) -> int:
    session = await store.create_session(db, owner_principal="op-1", model_id="gpt-6-luna")
    return session.id


async def test_a_level_survives_the_round_trip(db) -> None:
    session_id = await _session(db)
    at = datetime(2026, 1, 3, 12, 0, tzinfo=UTC)

    [written] = await store.add_drawings(
        db,
        session_id=session_id,
        symbol="US100",
        geometries=[ChartLevel(price=21500.0, at=at, label="weekly high", color="--color-up")],
    )

    [read] = await store.list_drawings(db, symbol="US100")
    assert read.id == written.id
    assert read.symbol == "US100"
    assert read.session_id == session_id
    assert isinstance(read.geometry, ChartLevel)
    assert read.geometry.price == 21500.0
    assert read.geometry.at == at
    assert read.geometry.label == "weekly high"
    assert read.geometry.color == "--color-up"


async def test_a_level_without_a_moment_is_open_from_the_start(db) -> None:
    session_id = await _session(db)
    [written] = await store.add_drawings(
        db, session_id=session_id, symbol="US100", geometries=[ChartLevel(price=21500.0)]
    )

    [read] = await store.list_drawings(db, symbol="US100")
    assert read.id == written.id
    assert isinstance(read.geometry, ChartLevel)
    assert read.geometry.at is None


async def test_a_zone_survives_the_round_trip(db) -> None:
    session_id = await _session(db)
    start = datetime(2026, 1, 3, 0, 0, tzinfo=UTC)
    end = datetime(2026, 1, 4, 0, 0, tzinfo=UTC)

    await store.add_drawings(
        db,
        session_id=session_id,
        symbol="US100",
        geometries=[ChartZone(top=21600.0, bottom=21400.0, from_=start, to=end)],
    )

    [read] = await store.list_drawings(db, symbol="US100")
    assert isinstance(read.geometry, ChartZone)
    assert (read.geometry.top, read.geometry.bottom) == (21600.0, 21400.0)
    assert (read.geometry.from_, read.geometry.to) == (start, end)


async def test_a_zone_with_top_below_bottom_is_refused_by_the_database(db) -> None:
    session_id = await _session(db)

    with pytest.raises(asyncpg.CheckViolationError):
        await store.add_drawings(
            db,
            session_id=session_id,
            symbol="US100",
            geometries=[ChartZone(top=100.0, bottom=200.0)],
        )


async def test_a_trendline_survives_the_round_trip(db) -> None:
    session_id = await _session(db)
    a = datetime(2026, 1, 3, 0, 0, tzinfo=UTC)
    b = datetime(2026, 1, 5, 0, 0, tzinfo=UTC)

    await store.add_drawings(
        db,
        session_id=session_id,
        symbol="US100",
        geometries=[
            ChartTrendline(
                a=ChartTrendlinePoint(time=a, price=21000.0),
                b=ChartTrendlinePoint(time=b, price=21800.0),
            )
        ],
    )

    [read] = await store.list_drawings(db, symbol="US100")
    assert isinstance(read.geometry, ChartTrendline)
    assert (read.geometry.a.time, read.geometry.a.price) == (a, 21000.0)
    assert (read.geometry.b.time, read.geometry.b.price) == (b, 21800.0)


async def test_a_trendline_with_its_second_point_not_later_is_refused_by_the_database(db) -> None:
    session_id = await _session(db)
    same = datetime(2026, 1, 3, 0, 0, tzinfo=UTC)

    with pytest.raises(asyncpg.CheckViolationError):
        await store.add_drawings(
            db,
            session_id=session_id,
            symbol="US100",
            geometries=[
                ChartTrendline(
                    a=ChartTrendlinePoint(time=same, price=21000.0),
                    b=ChartTrendlinePoint(time=same, price=21800.0),
                )
            ],
        )


async def test_a_non_positive_price_is_refused_by_the_database(db) -> None:
    session_id = await _session(db)

    with pytest.raises(asyncpg.CheckViolationError):
        await store.add_drawings(
            db, session_id=session_id, symbol="US100", geometries=[ChartLevel(price=0.0)]
        )


async def test_list_only_answers_for_the_symbol_asked(db) -> None:
    session_id = await _session(db)
    await store.add_drawings(
        db, session_id=session_id, symbol="US100", geometries=[ChartLevel(price=21500.0)]
    )
    await store.add_drawings(
        db, session_id=session_id, symbol="GOLD", geometries=[ChartLevel(price=2000.0)]
    )

    assert len(await store.list_drawings(db, symbol="US100")) == 1
    assert len(await store.list_drawings(db, symbol="GOLD")) == 1
    assert await store.list_drawings(db, symbol="SILVER") == []


async def test_count_matches_what_list_would_return(db) -> None:
    session_id = await _session(db)
    await store.add_drawings(
        db,
        session_id=session_id,
        symbol="US100",
        geometries=[ChartLevel(price=21500.0), ChartLevel(price=21600.0)],
    )

    assert await store.count_drawings(db, symbol="US100") == 2


async def test_remove_deletes_only_the_ids_named(db) -> None:
    session_id = await _session(db)
    kept, removed = await store.add_drawings(
        db,
        session_id=session_id,
        symbol="US100",
        geometries=[ChartLevel(price=21500.0), ChartLevel(price=21600.0)],
    )

    actually_removed = await store.remove_drawings(db, symbol="US100", ids=[removed.id])

    assert actually_removed == [removed.id]
    remaining = await store.list_drawings(db, symbol="US100")
    assert [d.id for d in remaining] == [kept.id]


async def test_remove_ignores_an_id_belonging_to_another_symbol(db) -> None:
    session_id = await _session(db)
    [us100_level] = await store.add_drawings(
        db, session_id=session_id, symbol="US100", geometries=[ChartLevel(price=21500.0)]
    )
    await store.add_drawings(
        db, session_id=session_id, symbol="GOLD", geometries=[ChartLevel(price=2000.0)]
    )

    # Asking GOLD to remove US100's id must not touch it — the id exists, just not here.
    actually_removed = await store.remove_drawings(db, symbol="GOLD", ids=[us100_level.id])

    assert actually_removed == []
    assert len(await store.list_drawings(db, symbol="US100")) == 1


async def test_a_drawing_outlives_the_session_that_made_it(db) -> None:
    session_id = await _session(db)
    [written] = await store.add_drawings(
        db, session_id=session_id, symbol="US100", geometries=[ChartLevel(price=21500.0)]
    )

    await store.delete_session(db, session_id=session_id, owner_principal="op-1")
    # `delete_session` is a soft delete and would not exercise `ON DELETE SET NULL` on its own, so the row
    # is deleted for real here, the way an operator's account removal one day might.
    await db.execute("DELETE FROM sessions WHERE id = $1", session_id)

    [read] = await store.list_drawings(db, symbol="US100")
    assert read.id == written.id
    assert read.session_id is None


async def test_update_changes_only_the_fields_given(db) -> None:
    session_id = await _session(db)
    [written] = await store.add_drawings(
        db,
        session_id=session_id,
        symbol="US100",
        geometries=[ChartLevel(price=21500.0, label="old label")],
    )

    updated = await store.update_drawing(
        db, drawing_id=written.id, price_a=21700.0, price_b=None, label=None
    )

    assert updated is not None
    assert isinstance(updated.geometry, ChartLevel)
    assert updated.geometry.price == 21700.0
    # Label untouched: `None` here means "leave it", not "clear it" — `PatchSessionIn`'s
    # own convention.
    assert updated.geometry.label == "old label"


async def test_update_of_an_unknown_id_answers_none(db) -> None:
    result = await store.update_drawing(db, drawing_id=999_999, price_a=1.0, price_b=None, label=None)
    assert result is None


async def test_a_drawing_starts_lit(db) -> None:
    [written] = await store.add_drawings(
        db, session_id=None, symbol="US100", geometries=[ChartLevel(price=21500.0)]
    )
    assert written.hidden is False


async def test_hiding_and_showing_leave_everything_else_alone(db) -> None:
    """The whole point of hiding rather than removing (specs/agent-chart-drawings,
    "Zapalony rysunek jest tym samym rysunkiem")."""
    [written] = await store.add_drawings(
        db,
        session_id=None,
        symbol="US100",
        geometries=[ChartLevel(price=21500.0, label="weekly high", color="--color-drawing-1")],
    )

    assert await store.set_drawings_hidden(db, symbol="US100", ids=[written.id], hidden=True) == [
        written.id
    ]
    [hidden] = await store.list_drawings(db, symbol="US100")
    assert hidden.hidden is True

    await store.set_drawings_hidden(db, symbol="US100", ids=[written.id], hidden=False)
    [shown] = await store.list_drawings(db, symbol="US100")
    assert shown.hidden is False
    assert shown.id == written.id
    assert shown.created_at == written.created_at
    assert shown.geometry == written.geometry


async def test_set_hidden_ignores_an_id_belonging_to_another_symbol(db) -> None:
    # Same scoping as `remove_drawings`: the caller compares this against what it asked
    # for, and an id from elsewhere must read as "not acted on".
    [elsewhere] = await store.add_drawings(
        db, session_id=None, symbol="GOLD", geometries=[ChartLevel(price=2400.0)]
    )

    switched = await store.set_drawings_hidden(
        db, symbol="US100", ids=[elsewhere.id], hidden=True
    )

    assert switched == []
    assert (await store.list_drawings(db, symbol="GOLD"))[0].hidden is False


async def test_update_leaves_visibility_alone_unless_asked(db) -> None:
    """`None` keeps meaning "leave it", which is what lets a price correction travel
    without saying anything about visibility."""
    [written] = await store.add_drawings(
        db, session_id=None, symbol="US100", geometries=[ChartLevel(price=21500.0)]
    )
    await store.set_drawings_hidden(db, symbol="US100", ids=[written.id], hidden=True)

    corrected = await store.update_drawing(
        db, drawing_id=written.id, price_a=21550.0, price_b=None, label=None
    )

    assert corrected is not None
    assert corrected.geometry.price == 21550.0
    assert corrected.hidden is True


async def test_update_can_switch_visibility_on_its_own(db) -> None:
    [written] = await store.add_drawings(
        db, session_id=None, symbol="US100", geometries=[ChartLevel(price=21500.0)]
    )

    corrected = await store.update_drawing(
        db, drawing_id=written.id, price_a=None, price_b=None, label=None, hidden=True
    )

    assert corrected is not None
    assert corrected.hidden is True
    assert corrected.geometry.price == 21500.0


async def test_count_counts_hidden_drawings_too(db) -> None:
    written = await store.add_drawings(
        db,
        session_id=None,
        symbol="US100",
        geometries=[ChartLevel(price=21500.0), ChartLevel(price=21400.0)],
    )
    await store.set_drawings_hidden(db, symbol="US100", ids=[written[0].id], hidden=True)

    assert await store.count_drawings(db, symbol="US100") == 2


async def test_a_span_survives_the_round_trip_without_a_price(db) -> None:
    session_id = await _session(db)
    start = datetime(2026, 12, 9, 0, 0, tzinfo=UTC)
    end = datetime(2026, 12, 10, 0, 0, tzinfo=UTC)
    await store.add_drawings(
        db,
        session_id=session_id,
        symbol="US100",
        geometries=[ChartSpan(start=start, end=end, label="FOMC", note="**Decyzja:** bez zmian")],
    )

    [read] = await store.list_drawings(db, symbol="US100")
    assert isinstance(read.geometry, ChartSpan)
    assert (read.geometry.start, read.geometry.end) == (start, end)
    assert read.geometry.note == "**Decyzja:** bez zmian"
    row = await db.fetchrow("SELECT price_a, price_b FROM chart_drawings WHERE id = $1", read.id)
    assert (row["price_a"], row["price_b"]) == (None, None)


async def test_a_span_ending_before_it_starts_is_refused_by_the_database(db) -> None:
    session_id = await _session(db)
    same = datetime(2026, 12, 9, 14, 30, tzinfo=UTC)

    with pytest.raises(asyncpg.CheckViolationError):
        await store.add_drawings(
            db, session_id=session_id, symbol="US100", geometries=[ChartSpan(start=same, end=same)]
        )


@pytest.mark.parametrize(
    ("kind", "price_a"),
    [("span", 21500.0), ("level", None), ("zone", None), ("trendline", None)],
)
async def test_a_price_is_what_separates_a_span_from_the_other_shapes(db, kind, price_a) -> None:
    # A span with a price, or a priced shape without one — the column went nullable, the shapes did not.
    with pytest.raises(asyncpg.CheckViolationError):
        await db.execute(
            "INSERT INTO chart_drawings (symbol, kind, time_a, price_a, time_b, price_b) VALUES ($1, $2, $3, $4, $5, $6)",
            "US100",
            kind,
            datetime(2026, 12, 9, tzinfo=UTC),
            price_a,
            datetime(2026, 12, 10, tzinfo=UTC) if kind in ("zone", "trendline") else None,
            21600.0 if kind in ("zone", "trendline") else None,
        )


async def test_a_note_past_its_limit_is_refused_by_the_database(db) -> None:
    session_id = await _session(db)

    with pytest.raises(asyncpg.CheckViolationError):
        await store.add_drawings(
            db,
            session_id=session_id,
            symbol="US100",
            geometries=[ChartLevel(price=21500.0, note="x" * (store.MAX_NOTE_CHARS + 1))],
        )


async def test_a_note_is_written_and_taken_away_keeping_the_drawing(db) -> None:
    session_id = await _session(db)
    [written] = await store.add_drawings(
        db, session_id=session_id, symbol="US100", geometries=[ChartLevel(price=21500.0, label="CPI")]
    )

    noted = await store.update_drawing(
        db, drawing_id=written.id, price_a=None, price_b=None, label=None, set_note=True, note="odczyt 3,1%"
    )
    assert noted is not None and noted.geometry.note == "odczyt 3,1%"
    kept = await store.update_drawing(db, drawing_id=written.id, price_a=None, price_b=None, label=None)
    assert kept is not None and kept.geometry.note == "odczyt 3,1%"
    cleared = await store.update_drawing(
        db, drawing_id=written.id, price_a=None, price_b=None, label=None, set_note=True, note=None
    )
    assert cleared is not None
    assert cleared.geometry.note is None
    assert (cleared.id, cleared.created_at, cleared.geometry.label) == (written.id, written.created_at, "CPI")


async def test_update_moves_a_spans_end(db) -> None:
    session_id = await _session(db)
    start = datetime(2026, 12, 9, tzinfo=UTC)
    [written] = await store.add_drawings(
        db, session_id=session_id, symbol="US100", geometries=[ChartSpan(start=start)]
    )
    later = datetime(2026, 12, 10, tzinfo=UTC)

    moved = await store.update_drawing(
        db, drawing_id=written.id, price_a=None, price_b=None, label=None, time_b=later
    )
    assert moved is not None and isinstance(moved.geometry, ChartSpan)
    assert (moved.geometry.start, moved.geometry.end) == (start, later)


async def test_set_notes_ignores_an_id_belonging_to_another_symbol(db) -> None:
    session_id = await _session(db)
    [ours] = await store.add_drawings(db, session_id=session_id, symbol="US100", geometries=[ChartLevel(price=1.0)])
    [theirs] = await store.add_drawings(db, session_id=session_id, symbol="GOLD", geometries=[ChartLevel(price=2.0)])

    written = await store.set_drawing_notes(db, symbol="US100", notes={ours.id: "a", theirs.id: "b"})

    assert written == [ours.id]
    [gold] = await store.list_drawings(db, symbol="GOLD")
    assert gold.geometry.note is None
