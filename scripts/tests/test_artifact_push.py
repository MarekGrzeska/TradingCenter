"""What a file becomes before it is sent as an artifact: its kind, its title, and the Google Fonts taken out of it."""

from __future__ import annotations

import pytest

import artifact_push
from skill_push import Refused

PAGE = """<!DOCTYPE html>
<title>US100: box bez wsparcia &amp; gammy</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet"
      href="https://fonts.googleapis.com/css2?family=Karla&display=swap">
<style>@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap"); body { font-family: Karla, sans-serif; }</style>
<link rel="icon" href="data:,">
<h1>Analiza</h1>
"""


def test_a_file_of_another_kind_is_refused_naming_the_kinds_before_it_is_read(tmp_path) -> None:
    with pytest.raises(Refused, match=r"\.htm, \.html, \.md"):
        artifact_push.prepare(tmp_path / "raport.pdf")


def test_google_fonts_are_taken_out_and_listed_and_nothing_else_moves(tmp_path) -> None:
    path = tmp_path / "analiza.html"
    path.write_text(PAGE, encoding="utf-8")

    prepared = artifact_push.prepare(path)

    assert prepared.kind == "html"
    assert prepared.title == "US100: box bez wsparcia & gammy"
    assert [line.split(":", 1)[0] for line in prepared.removed] == ["line 3", "line 4", "line 6"]
    assert "fonts.g" not in prepared.body
    assert prepared.body.count("\n") == PAGE.count("\n")
    assert '<link rel="icon" href="data:,">' in prepared.body
    assert '<style> body { font-family: Karla, sans-serif; }</style>' in prepared.body


def test_an_unquoted_import_and_a_media_query_go_whole() -> None:
    body = "@import url(https://fonts.googleapis.com/css2?family=A:wght@400;700) screen;\n:root{--a:1}"

    assert artifact_push.without_google_fonts(body)[0] == "\n:root{--a:1}"


def test_markdown_takes_its_first_heading_and_a_given_title_wins(tmp_path) -> None:
    path = tmp_path / "notatka.md"
    path.write_text("Wstęp\n\n# Efekt lunchu na US100\n\n## Wyniki\n", encoding="utf-8")

    assert artifact_push.prepare(path).title == "Efekt lunchu na US100"
    assert artifact_push.prepare(path, "Inny").title == "Inny"


def test_a_refusal_of_the_store_is_printed_whole_and_nothing_is_reported_saved(tmp_path, monkeypatch, capsys) -> None:
    path = tmp_path / "skrypt.html"
    path.write_text("<title>x</title>\n<script>alert(1)</script>", encoding="utf-8")
    monkeypatch.setattr(artifact_push, "registration", lambda name: ("https://x/automations/mcp", "helper"))
    monkeypatch.setattr(artifact_push, "token_headers", lambda helper: {})

    def refuse(*args, **kwargs):
        raise Refused("the store refused skrypt.html:\n- line 2, column 1: <script> is not allowed")

    monkeypatch.setattr(artifact_push, "call_tool", refuse)

    assert artifact_push.main([str(path)]) == 1
    out, err = capsys.readouterr()
    assert "line 2, column 1: <script>" in err and "tradingcenter://" not in out


def test_house_sends_the_inside_of_body_as_body_html(tmp_path, monkeypatch) -> None:
    path = tmp_path / "rejestr.html"
    path.write_text("<header><h1>Rejestr badań</h1></header>", encoding="utf-8")
    monkeypatch.setattr(artifact_push, "registration", lambda name: ("https://x/automations/mcp", "helper"))
    monkeypatch.setattr(artifact_push, "token_headers", lambda helper: {})
    sent: list[dict] = []

    def save(url, headers, tool, arguments, label):
        sent.append(arguments)
        return {"id": 21, "title": arguments["title"], "size_bytes": 1}

    monkeypatch.setattr(artifact_push, "call_tool", save)

    assert artifact_push.main([str(path), "--house"]) == 0
    assert sent[0]["body_html"] == "<header><h1>Rejestr badań</h1></header>" and "body" not in sent[0]
    assert sent[0]["title"] == "Rejestr badań"
