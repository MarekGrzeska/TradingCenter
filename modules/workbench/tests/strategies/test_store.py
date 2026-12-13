"""Revisions as the database keeps them: never changed, numbered in order, not repeated for the same content, and never
deleted (`strategies-documents`)."""

from __future__ import annotations

import json

import pytest

from strategies import store
from strategies.document import servable, validate

from .builders import TRACKED, catalogue, document

pytestmark = pytest.mark.db


def checked(**changes):
    found, problems = validate(document(**changes), catalogue(), servable(TRACKED))
    assert found is not None, problems
    return found


async def test_an_edit_is_the_next_revision_and_the_previous_one_stays_as_it_was(pool) -> None:
    first = await store.create(pool, checked(), "operator")
    async with pool.acquire() as conn:
        before = await conn.fetchrow("SELECT document::text, content_hash FROM strategy_revisions WHERE n = 1")

    second = await store.save_revision(pool, first.strategy_id, checked(name="renamed"), "operator")

    async with pool.acquire() as conn:
        after = await conn.fetchrow("SELECT document::text, content_hash FROM strategy_revisions WHERE n = 1")
        summary = await store.get_strategy(conn, first.strategy_id)
    assert (second.revision, second.created) == (2, True)
    assert before == after
    assert (summary.name, summary.latest_revision) == ("renamed", 2)


async def test_saving_the_same_content_again_creates_nothing_and_answers_the_latest(pool) -> None:
    first = await store.create(pool, checked(), "operator")

    again = await store.save_revision(pool, first.strategy_id, checked(), "agent")

    async with pool.acquire() as conn:
        count = await conn.fetchval("SELECT count(*) FROM strategy_revisions")
    assert (again.revision, again.created, count) == (1, False, 1)


async def test_an_archived_strategy_leaves_the_list_and_keeps_its_runs(pool) -> None:
    saved = await store.create(pool, checked(), "operator")
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO runs (strategy_id, revision, request, status) VALUES ($1, 1, $2::jsonb, 'done')",
            saved.strategy_id, json.dumps({}),
        )
        archived = await store.set_archived(conn, saved.strategy_id, True)
        listed = await store.list_strategies(conn)
        only_archived = await store.list_strategies(conn, archived=True)
        runs = await conn.fetchval("SELECT count(*) FROM runs WHERE strategy_id = $1", saved.strategy_id)

    assert archived.archived_at is not None and archived.trials == 1
    assert listed == [] and [s.id for s in only_archived] == [saved.strategy_id]
    assert runs == 1


async def test_a_revision_is_read_by_number_or_as_the_latest(pool) -> None:
    saved = await store.create(pool, checked(), "operator")
    await store.save_revision(pool, saved.strategy_id, checked(name="second"), "operator")

    async with pool.acquire() as conn:
        latest = await store.get_revision(conn, saved.strategy_id)
        first = await store.get_revision(conn, saved.strategy_id, 1)
        with pytest.raises(store.NotFound):
            await store.get_revision(conn, saved.strategy_id, 9)

    assert (latest.n, latest.document["name"]) == (2, "second")
    assert first.document["name"] == document()["name"]


async def test_a_save_based_on_a_revision_no_longer_the_latest_is_a_conflict_and_saves_nothing(pool) -> None:
    first = await store.create(pool, checked(), "operator")
    await store.save_revision(pool, first.strategy_id, checked(name="agent's"), "agent", based_on=1)

    with pytest.raises(store.Conflict) as refused:
        await store.save_revision(pool, first.strategy_id, checked(name="operator's"), "operator", based_on=1)
    unchanged = await store.save_revision(pool, first.strategy_id, checked(name="agent's"), "operator", based_on=1)

    async with pool.acquire() as conn:
        count = await conn.fetchval("SELECT count(*) FROM strategy_revisions")
    assert refused.value.latest == 2 and count == 2
    assert (unchanged.revision, unchanged.created) == (2, False)


# Labels and origin (`strategies-documents`): the rules themselves are `test_labels.py`'s; these show the row keeps them.


async def _with_headline(conn, strategy_id: int, annual: float) -> int:
    from .builders import run_in_state

    run_id = await run_in_state(conn, strategy_id, "done")
    await conn.execute(
        "UPDATE runs SET headline = $2::jsonb, finished_at = now() WHERE id = $1",
        run_id, json.dumps({"trades": 4, "return_pct": annual / 2, "annual_return_pct": annual, "sharpe": 1.1}),
    )
    return run_id


async def test_the_origin_is_set_at_creation_and_a_later_revision_does_not_change_it(pool) -> None:
    saved = await store.create(pool, checked(), "agent")
    await store.save_revision(pool, saved.strategy_id, checked(name="by hand"), "operator")
    automated = await store.create(pool, checked(name="lab"), "agent", store.Origin("automation", "strategy-lab", 41))

    async with pool.acquire() as conn:
        first = await store.get_strategy(conn, saved.strategy_id)
        lab = await store.get_strategy(conn, automated.strategy_id)

    assert (first.origin, first.latest_author) == ("agent", "operator")
    assert (lab.origin, lab.origin_automation, lab.origin_run_id) == ("automation", "strategy-lab", 41)
    assert (first.status, first.group, first.tags) == ("new", None, [])


async def test_a_label_change_is_neither_a_revision_nor_a_trial(pool) -> None:
    saved = await store.create(pool, checked(), "operator")
    await store.save_revision(pool, saved.strategy_id, checked(name="second"), "operator")
    async with pool.acquire() as conn:
        await _with_headline(conn, saved.strategy_id, 0.1)
        before = await store.get_strategy(conn, saved.strategy_id)

        [after] = await store.set_labels(conn, [saved.strategy_id], store.LabelChange(status="rejected", group="FOMC"))
        revisions = await conn.fetchval("SELECT count(*) FROM strategy_revisions")

    assert (after.status, after.group) == ("rejected", "FOMC")
    assert (after.latest_revision, after.trials, revisions) == (before.latest_revision, before.trials, 2)


async def test_labels_are_written_for_all_named_or_for_none(pool) -> None:
    ids = [(await store.create(pool, checked(name=f"s{i}"), "operator")).strategy_id for i in range(3)]
    async with pool.acquire() as conn:
        await store.set_labels(conn, ids[:1], store.LabelChange(add_tags=[f"t{i}" for i in range(12)]))

        with pytest.raises(store.LabelsRefused) as missing:
            await store.set_labels(conn, [*ids, 999], store.LabelChange(status="watch"))
        with pytest.raises(store.LabelsRefused) as crowded:
            await store.set_labels(conn, ids, store.LabelChange(status="watch", add_tags=["momentum"]))
        statuses = [s.status for s in await store.list_strategies(conn)]

    assert missing.value.missing == [999]
    assert [p.message for p in crowded.value.problems] == [
        f"strategy {ids[0]} „s0” would have 13 tags; a strategy has at most 12"
    ]
    assert statuses == ["new", "new", "new"]


async def test_a_group_spelled_in_another_case_joins_the_one_in_use_unless_all_of_it_is_renamed(pool) -> None:
    a, b, c = [(await store.create(pool, checked(name=n), "operator")).strategy_id for n in "abc"]
    async with pool.acquire() as conn:
        await store.set_labels(conn, [a, b], store.LabelChange(group="FOMC"))
        [joined] = await store.set_labels(conn, [c], store.LabelChange(group=" fomc "))
        renamed = await store.set_labels(conn, [a, b, c], store.LabelChange(group="Fed"))
        groups = await store.groups_in_use(conn)

    assert joined.group == "FOMC"
    assert {s.group for s in renamed} == {"Fed"} and groups == [("Fed", 3)]


async def test_an_archived_strategy_of_the_group_does_not_keep_its_old_spelling_against_a_rename(pool) -> None:
    a, b = [(await store.create(pool, checked(name=n), "operator")).strategy_id for n in "ab"]
    async with pool.acquire() as conn:
        await store.set_labels(conn, [a, b], store.LabelChange(group="fomc"))
        await store.set_archived(conn, b, True)

        [renamed] = await store.set_labels(conn, [a], store.LabelChange(group="FOMC"))

    assert renamed.group == "FOMC"


async def test_filters_narrow_jointly_and_the_groups_in_use_ignore_them(pool) -> None:
    ids = [(await store.create(pool, checked(name=f"Poranek {i}"), "operator")).strategy_id for i in range(3)]
    async with pool.acquire() as conn:
        await store.set_labels(conn, ids[:2], store.LabelChange(group="FOMC"))
        await store.set_labels(conn, ids[1:], store.LabelChange(status="candidate", add_tags=["Momentum"]))

        both = await store.list_strategies(conn, where=store.Filter(group="fomc", status="candidate"))
        tagged = await store.list_strategies(conn, where=store.Filter(tag=" MOMENTUM", name="poranek 2"))
        groups = await store.groups_in_use(conn)

        blank = await store.list_strategies(conn, where=store.Filter(group="", tag=" ", symbol="", status="candidate"))

    assert [s.id for s in both] == [ids[1]]
    assert [s.id for s in tagged] == [ids[2]]
    assert groups == [("FOMC", 2)]
    assert sorted(s.id for s in blank) == ids[1:]


async def test_the_list_carries_the_newest_finished_run_and_the_older_one_once_it_is_deleted(pool) -> None:
    from strategies import runs

    saved = await store.create(pool, checked(), "operator")
    async with pool.acquire() as conn:
        empty = (await store.get_strategy(conn, saved.strategy_id)).latest_run
        older = await _with_headline(conn, saved.strategy_id, 0.04)
        newer = await _with_headline(conn, saved.strategy_id, 0.12)
        latest = (await store.get_strategy(conn, saved.strategy_id)).latest_run
        await runs.delete_runs(conn, [newer])
        after = (await store.get_strategy(conn, saved.strategy_id)).latest_run

    assert empty is None
    assert latest is not None and (latest.run_id, latest.annual_return_pct, latest.trades) == (newer, 0.12, 4)
    assert after is not None and after.run_id == older
