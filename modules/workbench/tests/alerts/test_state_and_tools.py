"""How the package says it is doing, and the tools through which a conversation reads what became of a rule and asks what a
change would make of one."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from tc_runtime.liveness import Heartbeats, LoopHeartbeat

from alerts import store
from workbench.local_tools import ConversationLocalTools, TeamsLocalTools

from .builders import FakePusher, condition, event, rule, said

pytestmark = pytest.mark.db

NOW = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def beating(app) -> LoopHeartbeat:
    beat = LoopHeartbeat("clock", expected_seconds=5)
    app.state.heartbeats = Heartbeats(beat)
    return beat


async def saved(pool, candidate=None) -> int:
    async with pool.acquire() as conn:
        row = await store.insert_rule(conn, candidate or rule(), created_by="operator", now=NOW)
    return row["id"]


async def test_the_state_counts_rules_and_says_what_the_package_cannot_do(api, pool, db, app) -> None:
    await saved(pool)
    await saved(pool, rule(condition(), name="off", enabled=False))
    app.state.gateway = None
    app.state.drafter = None
    app.state.tools = None

    shown = (await api.get("/state")).json()

    assert (shown["rules_enabled"], shown["rules_disabled"]) == (1, 1)
    assert (shown["delivering"], shown["drafting"], shown["reading_values"], shown["pushing"]) == (False, False, False, False)


async def test_a_clock_that_has_never_ticked_says_so_and_how_long_it_has_been(api, beating, db) -> None:
    clock = (await api.get("/state")).json()["clock"]
    assert clock["ran"] is False and clock["expected_seconds"] == 5

    beating.beat()
    assert (await api.get("/state")).json()["clock"]["ran"] is True


async def test_a_recipient_who_is_gone_and_a_schema_that_moved_both_count_as_rules_with_problems(api, pool, door, db) -> None:
    await saved(pool)
    door.names = []

    assert (await api.get("/state")).json()["rules_with_defects"] == 1


async def test_a_rule_is_one_defect_however_many_things_are_wrong_and_many_rules_naming_one_gone_recipient_are_many(
    api, pool, door, db
) -> None:
    for _ in range(3):
        await saved(pool, rule(destination="gone"))
    await saved(pool)
    await db.execute("UPDATE rules SET defect = 'the schema moved' WHERE id = (SELECT min(id) FROM rules)")
    door.names = ["phone"]

    assert (await api.get("/state")).json()["rules_with_defects"] == 3


async def test_a_rule_that_became_ambiguous_because_its_recipient_got_a_second_bot_is_counted_once(api, pool, door) -> None:
    await saved(pool)
    door.bots = {"phone": ["postsbot", "filmsbot"]}

    assert (await api.get("/state")).json()["rules_with_defects"] == 1


async def test_fires_waiting_to_be_retried_are_counted(api, pool, db) -> None:
    rule_id = await saved(pool)
    async with pool.acquire() as conn:
        await store.record_fire(conn, rule_id, edge_at=NOW, text="x", value=1.0, now=NOW)

    assert (await api.get("/state")).json()["waiting_fires"] == 1


async def register_device(pool) -> None:
    async with pool.acquire() as conn:
        await store.register_device(conn, token="ab" * 32, environment="sandbox", app_version="1.0")


@pytest.fixture
def server(app, pool):
    app.state.pool = pool
    app.state.gateway = None
    app.state.pusher = None
    return app.state.mcp_server


WRITING = {"create_alert_rule", "replace_alert_rule", "switch_alert_rule", "delete_alert_rule"}


async def test_the_conversation_writes_rules_and_a_team_finds_no_tool_that_does(server, app) -> None:
    """`alerts-rules`, "Zespół szuka narzędzia zapisującego regułę"."""
    conversation = await ConversationLocalTools("alerts", server).list_tools()
    teams = await TeamsLocalTools("alerts", app.state.team_mcp_server).list_tools()

    assert {tool.name for tool in conversation} == {"alert_rules", "alert_fires", "propose_alert_change", *WRITING}
    assert {tool.name for tool in teams} == {"alert_rules", "alert_fires", "propose_alert_change"}
    # A proposal costs tokens, and a read-only tool with a number in its answer is one the catalogue offers to watch.
    assert {tool.name for tool in conversation if tool.read_only} == {"alert_rules", "alert_fires"}


async def _call(server, name: str, arguments: dict):
    return await ConversationLocalTools("alerts", server).call(name, arguments)


async def test_a_rule_the_agent_saved_is_the_agents_until_the_operator_writes_it(server, api, app, pool, db, door, tools) -> None:
    app.state.gateway, app.state.tools = door, tools
    pusher = FakePusher()
    app.state.pusher = pusher
    await register_device(pool)

    answer = json.loads((await _call(server, "create_alert_rule", {"rule": rule().model_dump(mode="json")})).text)
    by_agent = await db.fetchrow("SELECT created_by, updated_by FROM rules WHERE id = $1", answer["rule_id"])
    await api.put(f"/rules/{answer['rule_id']}", json=rule(name="po poprawce").model_dump(mode="json"))
    corrected = await db.fetchrow("SELECT created_by, updated_by FROM rules WHERE id = $1", answer["rule_id"])

    assert (by_agent["created_by"], by_agent["updated_by"]) == ("agent", "agent")
    assert (corrected["created_by"], corrected["updated_by"]) == ("agent", "operator")
    assert answer["value_now"] == 1.05 and answer["operator_told"] == "the operator was told by push on 1 device(s)"
    assert [(sent["title"], sent["body"], sent["link"]) for sent in pusher.sent] == [
        ("Agent założył regułę", "a rule", f"tradingcenter://alerts/rules/{answer['rule_id']}")
    ]


async def test_the_agent_replaces_an_operators_rule_with_a_proposal_and_is_its_last_author(server, api, app, pool, db, door, tools, drafter) -> None:
    """`alerts-api`, "Agent zastępuje regułę propozycją"."""
    app.state.gateway, app.state.tools = door, tools
    rule_id = await saved(pool)
    drafter.answers = [said(threshold="1.12")]

    proposed = json.loads((await _call(server, "propose_alert_change", {"rule_id": rule_id, "change": "podnieś próg do 1,12"})).text)
    answer = await _call(server, "replace_alert_rule", {"rule_id": rule_id, "rule": proposed["rule"]})

    row = await db.fetchrow("SELECT threshold, created_by, updated_by FROM rules WHERE id = $1", rule_id)
    assert answer.kind == "ok"
    assert (row["threshold"], row["created_by"], row["updated_by"]) == (Decimal("1.12"), "operator", "agent")


async def test_an_agents_rule_with_defects_is_refused_with_the_fields_the_form_would_get(server, api, app, door, tools) -> None:
    app.state.gateway, app.state.tools = door, tools
    bad = rule(condition(tool_name="add_channel"), destination="nobody").model_dump(mode="json")

    answer = await _call(server, "create_alert_rule", {"rule": bad})
    form = await api.post("/rules", json=bad)

    assert answer.kind != "ok"
    assert {d["field"] for d in json.loads(answer.text.partition(": ")[2] or answer.text)["defects"]} == {
        d["field"] for d in form.json()["detail"]["defects"]
    }


async def test_without_apns_the_agents_write_stands_and_says_the_operator_was_not_told(server, api, app, db, door, tools) -> None:
    app.state.gateway, app.state.tools = door, tools
    app.state.pusher = None

    answer = json.loads((await _call(server, "create_alert_rule", {"rule": rule().model_dump(mode="json")})).text)

    assert await db.fetchval("SELECT count(*) FROM rules") == 1
    assert "brak APNs" in answer["operator_told"]


async def test_a_rule_is_removed_only_under_its_own_name(server, pool, db) -> None:
    rule_id = await saved(pool, rule(name="US100 przy EMA 12"))

    wrong = await _call(server, "delete_alert_rule", {"rule_id": rule_id, "name": "EURUSD"})
    right = await _call(server, "delete_alert_rule", {"rule_id": rule_id, "name": "US100 przy EMA 12"})

    assert wrong.kind != "ok" and "is called 'US100 przy EMA 12'" in wrong.text
    assert right.kind == "ok" and await db.fetchval("SELECT count(*) FROM rules") == 0


async def test_a_change_is_proposed_to_the_conversation_and_no_rule_moves(server, api, pool, drafter) -> None:
    rule_id = await saved(pool)
    drafter.answers = [said(threshold="1.12")]

    answer = await ConversationLocalTools("alerts", server).call("propose_alert_change", {"rule_id": rule_id, "change": "podnieś próg do 1,12"})

    got = json.loads(answer.text)
    assert got["rule"]["source"]["threshold"] == "1.12" and got["applied"] is False and "NOT been changed" in got["next_step"]
    async with pool.acquire() as conn:
        assert (await store.get_rule(conn, rule_id))["threshold"] == Decimal("1.10")


async def test_a_change_the_package_cannot_ask_for_comes_back_as_a_refusal_the_model_can_read(server, api, drafter) -> None:
    answer = await ConversationLocalTools("alerts", server).call("propose_alert_change", {"rule_id": 99, "change": "podnieś próg"})

    assert answer.kind != "ok" and "there is no rule 99" in answer.text and drafter.asked == []


async def test_the_rules_are_read_with_what_each_watches(server, pool, db, door, app) -> None:
    app.state.gateway = door
    await saved(pool, rule(condition(), name="EURUSD over 1.10"))

    answer = await ConversationLocalTools("alerts", server).call("alert_rules", {})

    row = json.loads(answer.text)["rules"][0]
    assert row["name"] == "EURUSD over 1.10"
    assert row["watches"] == "get_last_price(symbol=EURUSD).close gt 1.10, looked at every 60 s"
    # What the rule sends now, read from the rule — the history can predate a change to it.
    assert (row["message_template"], row["uses_default_message"], row["cooldown_seconds"], row["mode"]) == ("{rule}: {value}", True, 900, "repeat")
    assert row["problems"] == []


async def test_the_history_says_why_a_rule_was_quiet(server, pool, db) -> None:
    rule_id = await saved(pool)
    async with pool.acquire() as conn:
        await store.record_check(conn, rule_id, outcome="unavailable", reason="the tool could not be asked", now=NOW)
        await store.record_fire(conn, rule_id, edge_at=NOW, text="EURUSD is over 1.10", value=1.1, now=NOW)

    answer = json.loads((await ConversationLocalTools("alerts", server).call("alert_fires", {"rule_id": rule_id})).text)

    assert [check["what"] for check in answer["checks"]] == ["unavailable"]
    assert [(fire["state"], fire["text"]) for fire in answer["fires"]] == [("pending", "EURUSD is over 1.10")]


async def test_an_event_rule_is_described_by_its_filter(server, pool, db) -> None:
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO event_types (name, description, schema) VALUES ('youtube.film.read', 'd', '{}')")
    await saved(pool, rule(event()))

    row = json.loads((await ConversationLocalTools("alerts", server).call("alert_rules", {})).text)["rules"][0]

    assert row["watches"] == "every youtube.film.read"


async def test_a_clock_that_stopped_says_how_long_ago_and_is_told_apart_from_a_rule_that_never_fired(api, beating) -> None:
    from datetime import timedelta

    beating.beat(datetime.now(UTC) - timedelta(seconds=60))

    clock = (await api.get("/state")).json()["clock"]

    assert clock["ran"] is True
    assert clock["age_seconds"] >= 60 > 3 * clock["expected_seconds"]
