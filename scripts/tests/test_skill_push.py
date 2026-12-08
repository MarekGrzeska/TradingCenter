"""What a skill directory becomes before it is sent: SKILL.md, its text files by path, and what was left behind."""

from __future__ import annotations

import pytest

import skill_push


def test_text_files_go_by_relative_path_and_binaries_and_caches_stay_behind(tmp_path) -> None:
    (tmp_path / "SKILL.md").write_text("---\nname: psv-us100\ndescription: >\n  Analiza PSV\n---\n# PSV\n")
    (tmp_path / "references").mkdir()
    (tmp_path / "references" / "slownik.md").write_text("PSV — pojęcia")
    (tmp_path / "wykres.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "psv.cpython-312.pyc").write_bytes(b"\x00")

    skill_md, files, skipped = skill_push.collect(tmp_path)

    assert skill_push.front_matter(skill_md)["name"] == "psv-us100"
    assert files == {"references/slownik.md": "PSV — pojęcia"}
    assert skipped == ["wykres.png: not UTF-8 text"]


def test_a_skill_without_a_description_is_refused_before_anything_is_sent() -> None:
    with pytest.raises(skill_push.Refused, match="description"):
        skill_push.front_matter("---\nname: psv-us100\n---\n# PSV")
