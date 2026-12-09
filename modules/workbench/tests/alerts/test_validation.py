"""What a rule is refused for. One case per reason: the rule of how much test is enough — a domain rule once, at the
lowest layer that holds it — and the REST file asks only that the reasons reach the wire."""

from __future__ import annotations

import pytest

from alerts.contract import FilterTerm
from alerts.validation import validate

from .builders import FILM_SCHEMA, condition, event, known, rule, tool

QUIET = FilterTerm(attribute="channel", op="eq", value="Some channel")


def fields_of(candidate, **kwargs) -> set[str]:
    return {defect.field for defect in validate(candidate, known(**kwargs))}


def test_a_rule_that_can_work_has_no_defects() -> None:
    assert validate(rule(), known()) == []
    assert validate(rule(event([QUIET])), known()) == []


@pytest.mark.parametrize(
    ("source", "field"),
    [
        (condition(tool_name="get_candles_of_nothing"), "source.tool_name"),
        (condition(tool_name="add_channel"), "source.tool_name"),
        (condition(arguments={"symbol": "EURUSD", "limit": 3}), "source.arguments.limit"),
        (condition(arguments={"symbol": 7}), "source.arguments.symbol"),
        (condition(arguments={}), "source.arguments"),
        (condition(field_path="symbol"), "source.field_path"),
        (condition(field_path="close.missing"), "source.field_path"),
        (condition(poll_interval_seconds=5), "source.poll_interval_seconds"),
    ],
)
def test_a_value_rule_is_refused_for_each_reason_it_could_not_work(source, field) -> None:
    assert field in fields_of(rule(source))


@pytest.mark.parametrize(
    ("source", "field"),
    [
        (event(event_type="nobody.announced.this"), "source.event_type"),
        (event([FilterTerm(attribute="channle", op="eq", value="x")]), "source.filter.0.attribute"),
        (event([FilterTerm(attribute="channel", op="gt", value="x")]), "source.filter.0.op"),
        (event([FilterTerm(attribute="impact_score", op="gte", value="high")]), "source.filter.0.value"),
        (event([FilterTerm(attribute="channel", op="in", value="x")]), "source.filter.0.value"),
        (event([FilterTerm(attribute="instruments", op="contains", value=3)]), "source.filter.0.value"),
        (event([FilterTerm(attribute="forming", op="eq", value="yes")]), "source.filter.0.value"),
    ],
)
def test_an_event_rule_is_refused_for_each_reason_it_could_not_match(source, field) -> None:
    assert field in fields_of(rule(source))


def test_every_reason_is_named_at_once() -> None:
    bad = rule(condition(tool_name="add_channel"), destination="nobody", template="{nonsense}")

    assert fields_of(bad) == {"source.tool_name", "destination", "template"}


def test_a_recipient_the_door_does_not_know_is_refused_and_no_door_means_no_check() -> None:
    assert "destination" in fields_of(rule(destination="nobody"))
    assert validate(rule(destination="nobody"), known(destinations=None)) == []


def test_a_tool_that_publishes_no_answer_schema_is_let_through() -> None:
    schemaless = tool(output_schema={})

    assert validate(rule(condition(field_path="anything.at.all")), known(tools=[schemaless])) == []


@pytest.mark.parametrize(
    ("template", "refused"),
    [("{rule}: {value} {symbol}", False), ("{values}", True), ("{symbol.__class__}", True), ("{}", True)],
)
def test_a_template_may_fill_only_what_the_rule_has(template: str, refused: bool) -> None:
    assert ("template" in fields_of(rule(template=template))) is refused


def test_an_event_template_may_fill_the_attributes_of_its_type() -> None:
    assert "template" not in fields_of(rule(event(), template="{channel}: {impact_score} — {text}"))
    assert set(FILM_SCHEMA["properties"]) >= {"channel", "impact_score"}


def test_an_interval_below_the_floor_names_the_floor() -> None:
    [defect] = [
        d for d in validate(rule(condition(poll_interval_seconds=5)), known(min_interval_seconds=45)) if d.field.endswith("poll_interval_seconds")
    ]

    assert "45 s" in defect.message


MANY = {"phone": ("postsbot", "filmsbot")}


def test_a_recipient_with_several_bots_needs_the_rule_to_choose_one() -> None:
    assert "bot" in fields_of(rule(), destinations=MANY)
    assert fields_of(rule(bot="filmsbot"), destinations=MANY) == set()


def test_a_bot_the_recipient_is_not_reached_through_is_refused_at_the_bot_field() -> None:
    assert fields_of(rule(bot="otherbot"), destinations=MANY) == {"bot"}
    assert fields_of(rule(bot="@filmsbot"), destinations=MANY) == set()


def test_a_recipient_with_no_bot_yet_is_refused_at_the_recipient() -> None:
    assert fields_of(rule(), destinations={"phone": ()}) == {"destination"}


def test_a_rule_written_without_a_bot_still_works_for_a_recipient_with_one() -> None:
    assert fields_of(rule(), destinations={"phone": ("postsbot",)}) == set()


@pytest.mark.parametrize(
    ("overrides", "refused"),
    [
        ({"destination": None, "push_enabled": True}, set()),
        ({"destination": "phone", "push_enabled": True}, set()),
        ({"destination": None, "push_enabled": False}, {"destination"}),
        ({"destination": "  ", "push_enabled": False}, {"destination"}),
        ({"destination": None, "push_enabled": True, "bot": "bot"}, {"bot"}),
    ],
)
def test_a_rule_tells_through_telegram_push_or_both_and_never_through_nothing(overrides, refused) -> None:
    assert fields_of(rule(**overrides)) == refused


# --- a rule that starts an automation -------------------------------------------------------------------------------

RUN_FINISHED_SCHEMA = {"type": "object", "properties": {"automation": {"type": "string"}, "status": {"type": "string"}}}


def automation_fields(candidate, *, automations=None, **kwargs) -> set[str]:
    from .builders import PSV

    present = {PSV.name: PSV} if automations is None else automations
    return fields_of(candidate, automations=present or None, **kwargs)


@pytest.mark.parametrize(
    ("overrides", "refused"),
    [
        # Tells nobody and starts the analysis: a rule that does something.
        ({"destination": None, "automation": "psv-us100", "automation_input": {"url": "{text}"}}, set()),
        ({"automation": "nothing-by-that-name", "automation_input": {"url": "{text}"}}, {"automation"}),
        ({"automation": "psv-us100", "automation_input": {}}, {"automation_input.url"}),
        ({"automation": "psv-us100", "automation_input": {"url": "{text}", "colour": "red"}}, {"automation_input.colour"}),
        ({"automation": "psv-us100", "automation_input": {"url": "{nowhere}"}}, {"automation_input.url"}),
        ({"automation_input": {"url": "{text}"}}, {"automation_input"}),
    ],
)
def test_the_automation_a_rule_starts_exists_and_its_input_is_filled_from_what_the_rule_has(overrides, refused) -> None:
    assert automation_fields(rule(event(), **overrides)) == refused


def test_a_rule_cannot_start_an_automation_where_the_package_is_not_part_of_the_process() -> None:
    candidate = rule(event(), automation="psv-us100", automation_input={"url": "{text}"})

    found = validate(candidate, known())

    assert [(d.field, d.message) for d in found] == [("automation", "the automations package is not part of this process")]


def test_a_rule_on_a_finished_run_may_tell_but_never_start_a_run() -> None:
    types = {"automations.run.finished": RUN_FINISHED_SCHEMA}
    on_finish = event(event_type="automations.run.finished")

    assert automation_fields(rule(on_finish, destination=None, push_enabled=True), event_types=types) == set()
    looping = rule(on_finish, automation="psv-us100", automation_input={"url": "{automation}"})
    found = validate(looping, known(event_types=types, automations={}))
    assert [d.field for d in found] == ["automation"] and "loop" in found[0].message


def test_an_alarm_without_push_is_refused_at_the_alarm() -> None:
    assert fields_of(rule(alarm=True, push_enabled=False)) == {"alarm"}
    assert fields_of(rule(alarm=True, push_enabled=True)) == set()
