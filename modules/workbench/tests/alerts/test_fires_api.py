"""The archive of fires: every rule's, whichever way it told, paged back without a gap, and kept after the rule is gone."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from alerts import store

from .builders import condition, rule

pytestmark = pytest.mark.db

T0 = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


async def fired(pool, count: int, **overrides) -> tuple[int, list[int]]:
    async with pool.acquire() as conn:
        saved = await store.insert_rule(conn, rule(condition(), **overrides), created_by="operator", now=T0)
        ids = [
            await store.record_fire(
                conn, saved["id"], edge_at=T0 + timedelta(seconds=n), text=f"EURUSD {n} " + "x" * 300, value=1.1,
                now=T0, target="tradingcenter://chart/EURUSD",
            )
            for n in range(count)
        ]
    return saved["id"], [one for one in ids if one is not None]


async def test_pages_go_back_without_a_repeat_or_a_gap_and_a_telegram_only_rule_is_on_them(api, pool) -> None:
    _, ids = await fired(pool, 7, name="Telegram only")

    first = (await api.get("/fires", params={"limit": 3})).json()
    second = (await api.get("/fires", params={"limit": 3, "before": first["next"]})).json()
    third = (await api.get("/fires", params={"limit": 3, "before": second["next"]})).json()

    seen = [item["id"] for page in (first, second, third) for item in page["items"]]
    assert seen == sorted(ids, reverse=True)
    assert third["next"] is None
    top = first["items"][0]
    assert (top["rule_name"], top["state"], top["push_state"], len(top["excerpt"])) == ("Telegram only", "pending", None, 200)
    assert (await api.get("/fires", params={"limit": 51})).status_code == 422


async def test_a_fire_outlives_its_rule_whole_with_the_rules_name_and_its_place(api, pool) -> None:
    rule_id, (fire,) = await fired(pool, 1, name="EURUSD over 1.10")

    assert (await api.delete(f"/rules/{rule_id}")).status_code == 204

    whole = (await api.get(f"/fires/{fire}")).json()
    assert (whole["rule_id"], whole["rule_name"]) == (None, "EURUSD over 1.10")
    assert len(whole["text"]) > 300
    assert whole["target"] == "tradingcenter://chart/EURUSD"
    # It was still waiting: let go rather than left for a delivery that reads a rule there is no longer.
    assert whole["state"] == "abandoned"
    assert [item["id"] for item in (await api.get("/fires")).json()["items"]] == [fire]
    assert (await api.get("/fires/999999")).status_code == 404
