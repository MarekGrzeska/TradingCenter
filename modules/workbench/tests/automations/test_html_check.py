"""The rule an artifact is saved under: self-contained and inert. One table, because the rule is the table."""

from __future__ import annotations

import pytest

from automations.html_check import html_problems, markdown_problems

ACCEPTED = [
    (
        "inline SVG and a link to the source",
        '<svg viewBox="0 0 10 10"><rect width="5" height="5"/></svg><a href="https://comparic.pl/psv/">źródło</a>',
    ),
    ("an image embedded as data", '<img src="data:image/png;base64,iVBORw0KGgo=" alt="">'),
    ("a style with a gradient referenced inside the document", '<style>.a{fill:url(#g)}</style><p class="a">x</p>'),
    ("an SVG use of a symbol in the document", '<svg><use href="#level"/></svg>'),
    ("a fragment link and a mailto", '<a href="#notes">notes</a> <a href="mailto:x@example.com">x</a>'),
    ("the word onion in text and a title attribute", '<p title="on the chart">onion</p>'),
]

REFUSED = [
    ("a script", "<p>x</p><script>alert(1)</script>", "<script>"),
    ("an event handler", '<img src="data:image/png;base64,AA" onerror="x()">', "onerror="),
    ("a javascript: link split by a tab", '<a href="java\tscript:alert(1)">x</a>', "javascript:"),
    ("a frame", '<iframe srcdoc="<b>x</b>"></iframe>', "<iframe>"),
    ("a form", '<form action="https://x.example/"><button>x</button></form>', "<form>"),
    ("an image from the network", '<img src="https://example.com/a.png">', "src="),
    ("a stylesheet link", '<link rel="stylesheet" href="https://fonts.googleapis.com/css2">', "<link>"),
    ("an @import", "<style>@import 'https://x.example/a.css';</style>", "@import"),
    ("a url() hidden by a CSS escape", '<p style="background:u\\72 l(https://x.example/p.gif)">x</p>', "url("),
    ("an SVG image from the network", '<svg><image href="https://x.example/i.png"/></svg>', "href="),
    ("a srcset", '<img src="data:," srcset="https://x.example/2x.png 2x">', "srcset="),
    ("a refresh", '<meta http-equiv="Refresh" content="0;url=https://x.example/">', "refresh"),
    ("an animated href", '<svg><a><set attributeName="href" to="https://x.example/"/></a></svg>', "<set>"),
    ("a base", '<base href="https://x.example/">', "<base>"),
    ("upper case does not hide a script", "<SCRIPT SRC=//x.example/a.js></SCRIPT>", "<script>"),
]


@pytest.mark.parametrize(("case", "document"), ACCEPTED, ids=[c for c, _ in ACCEPTED])
def test_a_self_contained_document_is_accepted(case: str, document: str) -> None:
    assert html_problems(document) == []


@pytest.mark.parametrize(("case", "document", "named"), REFUSED, ids=[c for c, _, _ in REFUSED])
def test_each_way_out_is_refused_with_its_place(case: str, document: str, named: str) -> None:
    problems = html_problems(document)

    assert problems, case
    assert any(named.lower() in str(p).lower() for p in problems), [str(p) for p in problems]
    assert all(p.line >= 1 and p.column >= 1 for p in problems)


def test_every_problem_is_reported_not_only_the_first() -> None:
    document = '<script>x</script>\n<img src="https://a.example/x.png">\n<a href="javascript:y()">z</a>'

    assert [p.line for p in html_problems(document)] == [1, 2, 3]


def test_markdown_is_held_to_the_same_rule_and_its_images_too() -> None:
    text = "# Analiza\n\n![wykres](https://x.example/w.png)\n\n<script>x</script>\n\n![ok](data:image/png;base64,AA)"

    assert [p.line for p in markdown_problems(text)] == [3, 5]
