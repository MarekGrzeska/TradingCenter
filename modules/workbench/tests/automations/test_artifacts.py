"""Artifacts: appended, listed without bodies, remembering the drawings their run left, and removed by the operator only."""

from __future__ import annotations

import pytest

from automations import artifacts
from automations.artifacts import MAX_BODY_BYTES, MAX_WORDS, check, like_pattern, search_words

from .builders import artifact, rest


def test_the_operators_percent_and_underscore_are_characters_not_wildcards() -> None:
    assert like_pattern("50%_a\\b") == "%50\\%\\_a\\\\b%"


def test_a_search_is_its_words_each_found_on_its_own() -> None:
    assert search_words("  PSV   8 grudnia ") == ["PSV", "8", "grudnia"]
    assert len(search_words(" ".join(["x"] * 20))) == MAX_WORDS


def test_a_body_past_two_megabytes_is_refused_naming_the_limit() -> None:
    reasons = check(artifact(body="<p>" + "x" * MAX_BODY_BYTES + "</p>"))

    assert any("2 MB" in reason for reason in reasons), reasons


def test_an_image_from_the_network_is_refused_with_its_place() -> None:
    reasons = check(artifact(body='<h1>x</h1>\n<img src="https://example.com/a.png">'))

    assert reasons == ["line 2, column 1: src= on <img> loads a resource from outside the document; embed it as data:"]


@pytest.mark.db
async def test_the_newest_of_a_collection_carries_the_drawings_its_run_left_and_no_body(db) -> None:
    await artifacts.save(db, artifact(drawings=(101, 102)), "agent", max_per_run=5)
    await artifacts.save(db, artifact(collection="przeglad-rana"), "agent", max_per_run=5)
    newest = await artifacts.save(db, artifact(drawings=(124, 138)), "agent", max_per_run=5)

    [found] = await artifacts.listing(db, collection="psv-us100", limit=1)

    assert found.id == newest
    assert (found.chart_drawings.symbol, found.chart_drawings.ids) == ("US100", [124, 138])  # pyright: ignore[reportOptionalMemberAccess]
    assert not hasattr(found, "body")


@pytest.mark.db
async def test_a_second_save_is_a_second_artifact_and_the_first_is_unchanged(db) -> None:
    first = await artifacts.save(db, artifact(body="<p>pierwsza</p>"), "agent", max_per_run=5)
    await artifacts.save(db, artifact(body="<p>druga</p>"), "agent", max_per_run=5)

    assert (await artifacts.read(db, first))[1] == "<p>pierwsza</p>"
    assert len(await artifacts.listing(db)) == 2


@pytest.mark.db
async def test_a_run_saves_only_while_running_and_up_to_its_ceiling(db) -> None:
    running = await db.fetchval(
        "INSERT INTO runs (automation_name, source, source_key, status) VALUES ('PSV', 'operator', 'k1', 'running') "
        "RETURNING id"
    )
    done = await db.fetchval(
        "INSERT INTO runs (automation_name, source, source_key, status) VALUES ('PSV', 'operator', 'k2', 'completed') "
        "RETURNING id"
    )

    await artifacts.save(db, artifact(run_id=running), "run", max_per_run=1)
    with pytest.raises(artifacts.ArtifactRefused, match="ceiling of 1"):
        await artifacts.save(db, artifact(run_id=running), "run", max_per_run=1)
    with pytest.raises(artifacts.ArtifactRefused, match="is completed"):
        await artifacts.save(db, artifact(run_id=done), "run", max_per_run=1)

    [saved] = await artifacts.listing(db)
    assert (saved.run_id, saved.automation) == (running, "PSV")


@pytest.mark.db
async def test_the_phone_reads_a_body_as_data_and_deletes_only_with_the_operator_action_role(
    app, pool, settings
) -> None:
    async with pool.acquire() as conn:
        saved = await artifacts.save(conn, artifact(), "agent", max_per_run=5)
    without_the_role = settings.model_copy(update={"operator_action_application_ids": ""})

    async with rest(app, pool, without_the_role, "ios") as phone:
        denied = await phone.delete(f"/artifacts/{saved}")
    async with rest(app, pool, settings, "ios") as phone:
        opened = await phone.get(f"/artifacts/{saved}")
        deleted = await phone.delete(f"/artifacts/{saved}")
        gone = await phone.get(f"/artifacts/{saved}")

    assert opened.headers["content-type"] == "application/json"
    assert opened.json()["body"].startswith("<h1>Analiza")
    assert denied.status_code == 403
    assert (deleted.status_code, gone.status_code) == (204, 404)


@pytest.mark.db
async def test_a_search_pages_both_ways_by_automation_and_never_reads_the_body(db) -> None:
    run = await db.fetchval(
        "INSERT INTO runs (automation_name, source, source_key, status) VALUES ('psv-us100', 'operator', 'k', 'running') "
        "RETURNING id"
    )
    ids = [await artifacts.save(db, artifact(run_id=run), "run", max_per_run=5) for _ in range(3)]
    await artifacts.save(db, artifact(), "agent", max_per_run=5)
    await artifacts.save(db, artifact(body="<p>FOMC tylko w treści</p>"), "agent", max_per_run=5)

    oldest = await artifacts.listing(db, automation="psv-us100", direction="oldest", limit=2)
    rest_of_it = await artifacts.listing(db, automation="psv-us100", direction="oldest", cursor=oldest[-1].id, limit=2)
    newest = await artifacts.listing(db, automation="psv-us100", limit=2)

    assert [a.id for a in oldest + rest_of_it] == ids
    assert [a.id for a in newest] == ids[:0:-1]
    assert len(await artifacts.listing(db, q="poziomy Z ARTYKUŁU")) == 5
    assert len(await artifacts.listing(db, q="artykułu Analiza 8.12")) == 5
    assert await artifacts.listing(db, q="FOMC") == []
    assert await artifacts.listing(db, q="%") == []
