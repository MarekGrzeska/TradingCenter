"""A sentence becomes a proposal and never a rule. The model is a fake that returns what a model would; the point is what is
done with it — that it is checked as hard as a typed rule, that it names what is wrong rather than substituting, and
that it costs what it costs and stops at the ceiling."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from alerts import drafts
from alerts import known as known_module
from alerts.drafts import Answer, Unusable
from alerts.gateway import Binding, Recipient

from .builders import FILM_SCHEMA, known, rule, said, tool

RECIPIENTS = [Recipient("phone", (Binding("bot", True),))]
TRACKED = ["EURUSD", "XAUUSD"]


def draft_of(answer: Answer, *, recipients=RECIPIENTS, symbols=TRACKED, push_enabled=False):
    return drafts.convert(answer, recipients=recipients, known=known(), symbols=symbols, push_enabled=push_enabled)


def fields(draft) -> set[str]:
    return {defect.field for defect in draft.defects}


def test_the_price_sentence_becomes_the_rule_it_describes() -> None:
    draft = draft_of(said())

    assert draft.defects == []
    assert draft.rule is not None
    assert (draft.rule.source.tool_name, draft.rule.source.threshold, draft.rule.cooldown_seconds) == ("get_last_price", "1.10", 3600)


def test_an_instrument_the_archive_does_not_follow_is_named_not_swapped_for_another() -> None:
    draft = draft_of(said(arguments_json=json.dumps({"symbol": "BTCUSD"})))

    assert "source.arguments.symbol" in fields(draft)
    assert draft.rule is not None and draft.rule.source.arguments == {"symbol": "BTCUSD"}


def test_a_sentence_that_names_nobody_gets_the_only_recipient_who_receives_and_says_so() -> None:
    draft = draft_of(said(destination=None))

    assert draft.rule is not None and draft.rule.destination == "phone"
    assert draft.defects == [] and "only one that receives" in draft.notes[0]


def test_with_several_recipients_and_none_named_the_field_is_left_empty_and_called_out() -> None:
    draft = draft_of(said(destination=None), recipients=[*RECIPIENTS, Recipient("tablet", (Binding("bot", True),))])

    assert [defect.field for defect in draft.defects] == ["destination"]
    assert draft.rule is not None and draft.rule.destination is None


def test_with_push_on_a_sentence_that_names_nobody_is_a_push_only_rule_not_a_defect() -> None:
    several = [*RECIPIENTS, Recipient("tablet", (Binding("bot", True),))]
    draft = draft_of(said(destination=None), recipients=several, push_enabled=True)

    assert draft.defects == []
    assert draft.rule is not None and (draft.rule.destination, draft.rule.push_enabled) == (None, True)


def test_a_draft_is_held_to_the_same_refusals_as_a_typed_rule() -> None:
    draft = draft_of(said(field_path="symbol", poll_interval_seconds=5, template="{nonsense}"))

    assert {"source.field_path", "source.poll_interval_seconds", "template"} <= fields(draft)


def test_what_the_model_could_not_map_comes_back_as_the_sentences_own_problems() -> None:
    draft = draft_of(said(problems=["„Ethereum” nie jest śledzone"], kind="none"))

    assert draft.rule is None
    assert [defect.field for defect in draft.defects] == ["sentence"]


def test_an_event_sentence_becomes_an_event_rule_with_a_filter() -> None:
    answer = said(
        kind="event",
        tool_name=None,
        arguments_json=None,
        field_path=None,
        comparison=None,
        threshold=None,
        poll_interval_seconds=None,
        event_type="youtube.film.read",
        filter=[{"attribute": "impact_score", "op": "gte", "value_json": "8"}],
        cooldown_seconds=None,
    )

    draft = draft_of(answer)

    assert draft.defects == []
    assert draft.rule is not None and draft.rule.source.filter[0].value == 8  # pyright: ignore[reportAttributeAccessIssue]
    assert set(FILM_SCHEMA["properties"]) >= {"impact_score"}


def test_a_change_keeps_what_the_model_is_not_asked_for_and_what_the_sentence_leaves_alone() -> None:
    current = rule(bot="bot", max_per_hour=4, enabled=False, push_enabled=True, alarm=True)

    draft = drafts.convert(
        said(threshold="1.12", destination=None), recipients=RECIPIENTS, known=known(), symbols=TRACKED, current=current
    )

    assert draft.defects == [] and draft.notes == []
    assert draft.rule is not None
    assert (draft.rule.source.threshold, draft.rule.destination) == ("1.12", "phone")  # pyright: ignore[reportAttributeAccessIssue]
    assert (draft.rule.bot, draft.rule.max_per_hour, draft.rule.enabled, draft.rule.alarm) == ("bot", 4, False, True)


def test_a_change_of_recipient_drops_the_bot_that_belonged_to_the_old_one() -> None:
    tablet = Recipient("tablet", (Binding("other", True),))
    draft = drafts.convert(
        said(destination="tablet"), recipients=[*RECIPIENTS, tablet], known=known(), symbols=TRACKED, current=rule(bot="bot")
    )

    assert draft.rule is not None and (draft.rule.destination, draft.rule.bot) == ("tablet", None)


def test_the_prompt_for_a_change_carries_the_rule_being_changed() -> None:
    prompt = drafts.system_prompt(known(), [], RECIPIENTS, TRACKED, rule(name="moja reguła"))

    assert "CURRENT RULE" in prompt and "moja reguła" in prompt
    assert "CURRENT RULE" not in drafts.system_prompt(known(), [], RECIPIENTS, TRACKED)


@pytest.mark.parametrize("payload", ["not json", "[]", '{"no": "kind"}'])
def test_an_answer_that_is_not_a_draft_is_unusable(payload) -> None:
    with pytest.raises(Unusable):
        draft_of(Answer(payload, "m", 1, 1))


def test_an_answer_with_arguments_that_are_not_json_is_a_problem_of_the_draft_not_a_crash() -> None:
    draft = draft_of(said(arguments_json="{symbol: EURUSD"))

    assert draft.rule is None and fields(draft) == {"sentence"}


def test_the_prompt_offers_what_exists_and_only_that() -> None:
    from .builders import tool

    prompt = drafts.system_prompt(known(), [tool(), tool("add_channel", read_only=False)], RECIPIENTS, TRACKED)

    assert "get_last_price" in prompt and "add_channel" not in prompt
    assert "youtube.film.read" in prompt and "EURUSD" in prompt and "phone" in prompt


def test_the_model_is_told_what_the_text_of_an_event_holds_so_it_does_not_claim_the_content_is_missing() -> None:
    schema = {"type": "object", "description": "`text` is the ready message: the post in Polish.", "properties": {"author": {"type": "string"}}}

    prompt = drafts.system_prompt(known(event_types={"social.post.read": schema}), [], RECIPIENTS, [])

    assert "`text` is the ready message: the post in Polish." in prompt
    assert "never say the content is unavailable" in prompt


def test_the_tracked_symbols_are_read_out_of_the_tools_answer_however_it_is_wrapped() -> None:
    assert known_module.symbols_from('{"result": [{"symbol": "A", "collection": "x"}, {"symbol": "B"}]}') == ["A", "B"]
    assert known_module.symbols_from('[{"symbol": "A"}]') == ["A"]
    assert known_module.symbols_from("nonsense") == []


def test_the_model_learns_the_formula_language_only_where_the_formula_tool_is_offered() -> None:
    """`alerts-drafts`, "Zdanie o cenie względem wskaźnika daje regułę z formułą"."""
    with_formulas = drafts.system_prompt(known(), [tool(), tool("formula_value")], RECIPIENTS, TRACKED)
    without = drafts.system_prompt(known(), [tool()], RECIPIENTS, TRACKED)

    assert 'formula "abs(close - ema(12))", comparison lte' in with_formulas
    assert "formuły cenowe są niedostępne" in without and "abs(close - ema(12))" not in without


def test_a_draft_is_told_it_has_no_drawing_ids_wherever_drawings_are_offered() -> None:
    """`agent-chart-drawings`: a rule over a drawing is the conversation's, which reads the drawings."""
    with_drawings = drafts.system_prompt(known(), [tool(), tool("drawing_distance")], RECIPIENTS, TRACKED)

    assert "use drawing_distance only when the CURRENT RULE already reads it" in with_drawings
    assert "drawing_distance" not in drafts.system_prompt(known(), [tool()], RECIPIENTS, TRACKED)


@pytest.mark.db
class TestTheRoute:
    async def test_a_sentence_returns_a_draft_stores_nothing_and_counts_its_tokens(self, api, drafter, db) -> None:
        drafter.answers = [said()]

        got = await api.post("/drafts", json={"sentence": "daj znać, gdy EURUSD przebije 1,10 w górę"})

        assert got.status_code == 200
        assert got.json()["rule"]["source"]["threshold"] == "1.10"
        assert await db.fetchval("SELECT count(*) FROM rules") == 0
        assert await db.fetchval("SELECT sum(input_tokens + output_tokens) FROM draft_usage") == 1500
        assert "daj znać" in drafter.asked[0][1] and "get_last_price" in drafter.asked[0][0]

    async def test_a_draft_whose_tool_refuses_to_be_read_says_so_as_a_defect(self, api, drafter, tools) -> None:
        drafter.answers = [said()]
        tools.refuses = True

        got = (await api.post("/drafts", json={"sentence": "daj znać, gdy EURUSD przebije 1,10 w górę"})).json()

        assert got["rule"] is not None
        assert [(d["field"], d["message"]) for d in got["defects"]] == [
            ("source.arguments", "the tool refused the call: no such pair")
        ]

    async def test_without_a_key_it_says_which_setting_and_the_rest_of_the_package_works(self, api, app) -> None:
        app.state.drafter = None

        refused = await api.post("/drafts", json={"sentence": "cokolwiek"})

        assert refused.status_code == 501 and "ALERTS_OPENAI_API_KEY" in refused.json()["detail"]["detail"]
        assert (await api.get("/catalog")).json()["drafting"] is False

    async def test_at_the_daily_ceiling_it_refuses_and_names_it(self, api, drafter, db, app) -> None:
        app.state.settings = app.state.settings.model_copy(update={"draft_daily_token_limit": 1000})
        drafter.answers = [said(), said()]

        first = await api.post("/drafts", json={"sentence": "pierwsze zdanie"})
        second = await api.post("/drafts", json={"sentence": "drugie zdanie"})

        assert first.status_code == 200
        assert second.status_code == 429 and "ALERTS_DRAFT_DAILY_TOKEN_LIMIT" in second.json()["detail"]["detail"]
        assert len(drafter.asked) == 1

    async def test_a_model_that_fails_or_answers_nonsense_is_a_bad_gateway_not_a_crash(self, api, drafter, db) -> None:
        drafter.answers = [RuntimeError("timeout"), Answer("nonsense", "m", 10, 10)]

        down = await api.post("/drafts", json={"sentence": "pierwsze zdanie"})
        nonsense = await api.post("/drafts", json={"sentence": "drugie zdanie"})

        assert (down.status_code, nonsense.status_code) == (502, 502)
        # The second was paid for, the first was not.
        assert await db.fetchval("SELECT count(*) FROM draft_usage") == 1

    async def test_a_sentence_about_a_rule_shows_the_model_that_rule_and_stores_nothing(self, api, drafter, db) -> None:
        saved = (await api.post("/rules", json=rule().model_dump(mode="json"))).json()
        drafter.answers = [said(threshold="1.12")]

        got = await api.post("/drafts", json={"sentence": "podnieś próg do 1,12", "rule_id": saved["id"]})

        assert got.status_code == 200 and got.json()["rule"]["source"]["threshold"] == "1.12"
        assert "CURRENT RULE" in drafter.asked[0][0] and '"threshold":"1.10"' in drafter.asked[0][0]
        assert await db.fetchval("SELECT threshold FROM rules WHERE id = $1", saved["id"]) == Decimal("1.10")

    async def test_a_sentence_about_a_rule_that_is_not_there_is_refused_without_asking_the_model(self, api, drafter) -> None:
        refused = await api.post("/drafts", json={"sentence": "podnieś próg", "rule_id": 99})

        assert refused.status_code == 404 and drafter.asked == []
