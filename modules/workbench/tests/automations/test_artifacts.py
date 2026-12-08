"""Artifacts: appended, listed without bodies, remembering the drawings their run left, and removed by the operator only."""

from __future__ import annotations

import pytest

from automations import artifacts
from automations.artifacts import MAX_BODY_BYTES, check

from .builders import artifact, rest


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
async def test_the_phone_reads_a_body_as_data_and_only_the_terminal_deletes(app, pool, settings) -> None:
    async with pool.acquire() as conn:
        saved = await artifacts.save(conn, artifact(), "agent", max_per_run=5)

    async with rest(app, pool, settings, "ios") as phone:
        opened = await phone.get(f"/artifacts/{saved}")
        denied = await phone.delete(f"/artifacts/{saved}")
    async with rest(app, pool, settings, "terminal") as terminal:
        deleted = await terminal.delete(f"/artifacts/{saved}")
        gone = await terminal.get(f"/artifacts/{saved}")

    assert opened.headers["content-type"] == "application/json"
    assert opened.json()["body"].startswith("<h1>Analiza")
    assert denied.status_code == 403
    assert (deleted.status_code, gone.status_code) == (204, 404)
