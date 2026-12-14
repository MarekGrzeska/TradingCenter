"""Automations: the closed set of tools a run may be given, the input checked against its fields, and a save refused for a
skill that is not in the store."""

from __future__ import annotations

import pytest

from automations import automations, catalogue
from automations.automations import InputField, Schedule, check, resolve_input

from .builders import automation, rest, saved_automation, skill

FORBIDDEN = [
    "mcp__tc-trading__place_order",
    "mcp__tc-trading-live__close_position",
    "mcp__tc-telegram__send_telegram_message",
    "mcp__tc-team-tools__run_team",
    "mcp__tc-alerts__create_alert_rule",
    "mcp__tc-automations__save_skill",
    "mcp__tc-automations__save_automation",
    "mcp__tc-strategies__save_strategy",
    "mcp__tc-strategies__run_backtest",
    "mcp__tc-strategies__label_strategy",
    "Bash",
]


def test_no_tool_that_writes_an_account_messages_runs_a_team_or_writes_a_rule_or_skill_is_in_the_catalogue() -> None:
    assert not set(FORBIDDEN) & catalogue.RUN_TOOL_NAMES


@pytest.mark.parametrize("tool", FORBIDDEN)
def test_a_profile_naming_a_forbidden_tool_is_refused_naming_it(tool: str) -> None:
    reasons = check(automation(tools=("WebFetch", tool)))

    assert reasons == [f"tools: {tool} is not one a run may be given"]


def test_a_profile_of_reads_drawings_a_saved_artifact_and_the_web_is_accepted() -> None:
    assert check(automation()) == []


RESEARCH = ("mcp__tc-strategies__automation_save_strategy", "mcp__tc-strategies__automation_run_backtest")


def test_a_backtest_profile_of_research_tools_questions_and_a_saved_artifact_is_accepted() -> None:
    tools = (*RESEARCH, "mcp__tc-strategies__read_strategy", "mcp__tc-automations__leave_questions",
             "mcp__tc-automations__read_operator_input", "mcp__tc-automations__save_artifact")

    assert check(automation(tools=tools)) == []


@pytest.mark.parametrize("stranger", ["WebFetch", "mcp__tc-youtube__read_transcript", "mcp__tc-social__read_post"])
def test_a_research_tool_beside_what_strangers_wrote_is_refused_naming_both(stranger: str) -> None:
    reasons = check(automation(tools=(stranger, RESEARCH[0], "mcp__tc-automations__save_artifact")))

    assert reasons == [f"tools: {stranger}, {RESEARCH[0]} — a run that writes strategies reads nothing strangers wrote"]


@pytest.mark.parametrize(("turns", "refused"), [(80, False), (400, False), (0, True), (1000, True)])
def test_the_turn_limit_is_between_1_and_400(turns: int, refused: bool) -> None:
    assert check(automation(max_turns=turns)) == (["max_turns: between 1 and 400"] if refused else [])


def test_a_schedule_of_bad_times_and_days_is_refused_field_by_field() -> None:
    reasons = check(automation(schedule=Schedule(times=["6:30", "24:00"], days=[0])))

    assert reasons == [
        "schedule.times: '6:30' is not HH:MM",
        "schedule.times: '24:00' is not HH:MM",
        "schedule.days: ISO weekdays, 1 (Monday) to 7 (Sunday), at least one",
    ]


def test_the_input_gets_its_defaults_and_every_misfit_is_named() -> None:
    fields = [InputField(name="url", required=True), InputField(name="depth", type="integer", default=2)]

    assert resolve_input(fields, {"url": "https://x"}) == ({"url": "https://x", "depth": 2}, [])
    assert resolve_input(fields, {"depth": True, "extra": 1})[1] == [
        "input.extra: the automation has no such field",
        "input.url: required",
        "input.depth: must be of type integer",
    ]


@pytest.mark.db
async def test_an_automation_naming_a_skill_not_in_the_store_is_refused_at_the_skill(db) -> None:
    with pytest.raises(automations.AutomationRefused, match="skill: there is no skill psv-us100"):
        await automations.save(db, automation())


@pytest.mark.db
async def test_a_saved_automation_is_enabled_listed_and_replaced_whole_by_name(db) -> None:
    await saved_automation(db)
    _, created = await automations.save(db, automation(timeout_minutes=30))

    [(found, last)] = await automations.listing(db)
    assert (created, found.enabled, found.timeout_minutes, last) == (False, True, 30, None)
    assert found.inputs[0] == InputField(name="url", required=True)


@pytest.mark.db
async def test_the_terminal_saves_and_runs_and_the_iphone_app_only_runs(app, pool, settings) -> None:
    async with pool.acquire() as conn:
        from automations import skills

        await skills.save(conn, skill(), "operator")
    body = {"skill": "psv-us100", "inputs": [{"name": "url", "required": True}], "tools": ["WebFetch"]}

    async with rest(app, pool, settings, "terminal") as terminal:
        saved = await terminal.put("/automations/psv-us100", json=body)
        refused = await terminal.put("/automations/psv-us100", json={**body, "tools": ["mcp__tc-trading__place_order"]})
        started = await terminal.post("/automations/psv-us100/runs", json={"input": {"url": "https://comparic.pl/a"}})
        run = await terminal.get(f"/runs/{started.json()['id']}")
        listed = await terminal.get("/automations")
    async with rest(app, pool, settings, "ios") as phone:
        run_from_phone = await phone.post("/automations/psv-us100/runs", json={"input": {"url": "x"}})
        save_from_phone = await phone.put("/automations/psv-us100", json=body)

    assert saved.json() == {"name": "psv-us100", "created": True}
    assert refused.status_code == 422 and "place_order" in refused.json()["reasons"][0]
    assert (run.json()["source"], run.json()["status"], run.json()["input"]) == (
        "operator", "queued", {"url": "https://comparic.pl/a"},
    )
    assert listed.json()["automations"][0]["last_run"]["id"] == started.json()["id"]
    assert (run_from_phone.status_code, save_from_phone.status_code) == (201, 403)
