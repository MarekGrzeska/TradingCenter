"""The label rules (`strategies-documents`): a closed list of statuses, tags kept once in lower case, and the ceilings —
tested here, once; the store, the route and the tool only show that a refusal reaches them."""

from __future__ import annotations

from strategies import labels
from strategies.labels import LabelChange


def test_a_tag_is_kept_once_in_lower_case_without_its_edges() -> None:
    assert labels.tags_after(["momentum"], LabelChange(add_tags=[" Momentum ", "Kalendarz"])) == ["momentum", "kalendarz"]


def test_tags_are_added_and_taken_away_never_replaced() -> None:
    after = labels.tags_after(["a", "b", "c"], LabelChange(add_tags=["d"], remove_tags=["B"]))

    assert after == ["a", "c", "d"]


def test_a_tag_both_added_and_taken_away_is_taken_away() -> None:
    assert labels.tags_after([], LabelChange(add_tags=["x"], remove_tags=["x"])) == []


def test_a_thirteenth_tag_names_the_strategy_and_the_ceiling() -> None:
    problem = labels.too_many_tags(7, "Poranek", [str(i) for i in range(13)])

    assert problem is not None and "strategy 7" in problem.message and "at most 12" in problem.message
    assert labels.too_many_tags(7, "Poranek", [str(i) for i in range(12)]) is None


def test_an_unknown_status_is_refused_with_the_allowed_ones() -> None:
    [problem] = labels.check(LabelChange(status="odrzucona"))

    assert problem.path == "status" and problem.hint == ", ".join(labels.STATUSES)
    assert labels.STATUSES == ("new", "research", "watch", "candidate", "demo", "live", "rejected")


def test_the_ceilings_of_a_group_and_a_tag_and_a_change_of_nothing() -> None:
    assert [p.path for p in labels.check(LabelChange(group="x" * 61))] == ["group"]
    assert labels.check(LabelChange(group=" " + "x" * 60 + " ")) == []
    assert [p.path for p in labels.check(LabelChange(add_tags=["x" * 33, " "]))] == ["add_tags[0]", "add_tags[1]"]
    assert [p.path for p in labels.check(LabelChange())] == ["labels"]


def test_an_empty_group_is_no_group() -> None:
    assert labels.group_name("  ") is None
    assert labels.group_name(" FOMC ") == "FOMC"
