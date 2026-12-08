"""Skills: the bounds a save is refused at, immutable revisions, and a delete that cannot orphan an automation."""

from __future__ import annotations

import pytest

from automations import skills
from automations.skills import MAX_FILE_BYTES, check

from .builders import rest, skill


@pytest.mark.parametrize(
    ("draft", "named"),
    [
        (skill(**{"../CLAUDE.md": "x"}), "../CLAUDE.md"),
        (skill(**{"/etc/passwd": "x"}), "/etc/passwd"),
        (skill(**{"a\\b.md": "x"}), "a\\b.md"),
        (skill(**{"wzorzec.md": "\ud800"}), "wzorzec.md is not valid UTF-8"),
        (skill(**{"obraz.png": "PNG\x00\x01"}), "obraz.png holds a NUL"),
        (skill(**{"duzy.md": "x" * (MAX_FILE_BYTES + 1)}), "duzy.md is"),
        (skill(**{f"p{i}.md": "x" * (MAX_FILE_BYTES - 10) for i in range(9)}), "at most 2097152 in all"),
        (skill(name="PSV US100"), "the name"),
        (skill(skill_md="   "), "SKILL.md is empty"),
    ],
)
def test_a_save_past_any_bound_is_refused_naming_it(draft, named: str) -> None:
    reasons = check(draft)

    assert any(named in reason for reason in reasons), reasons


def test_a_skill_with_text_files_in_folders_is_accepted() -> None:
    assert check(skill(**{"references/slownik.md": "PSV — pojęcia", "wzorzec.html": "<h1>x</h1>"})) == []


@pytest.mark.db
async def test_revisions_are_appended_and_a_save_with_nothing_changed_creates_none(db) -> None:
    first = await skills.save(db, skill(**{"wzorzec.md": "v1"}), "operator")
    same = await skills.save(db, skill(**{"wzorzec.md": "v1"}), "agent")
    changed = await skills.save(db, skill(**{"wzorzec.md": "v2"}), "agent")

    assert (first.revision, first.created) == (1, True)
    assert (same.revision, same.created) == (1, False)
    assert (changed.revision, changed.created) == (2, True)
    assert (await skills.read(db, "psv-us100", 1)).files == {"wzorzec.md": "v1"}
    assert (await skills.read(db, "psv-us100")).author == "agent"


@pytest.mark.db
async def test_a_refused_save_writes_nothing(db) -> None:
    with pytest.raises(skills.SkillRefused):
        await skills.save(db, skill(**{"../x": "y"}), "operator")

    assert await db.fetchval("SELECT count(*) FROM skills") == 0


@pytest.mark.db
async def test_a_skill_an_automation_names_cannot_be_deleted_and_the_refusal_names_it(db) -> None:
    await skills.save(db, skill(), "operator")
    await db.execute("INSERT INTO automations (name, skill_name) VALUES ('PSV rano', 'psv-us100')")

    with pytest.raises(skills.SkillRefused, match="PSV rano"):
        await skills.delete(db, "psv-us100")

    assert (await skills.read(db, "psv-us100")).n == 1


@pytest.mark.db
async def test_the_terminal_saves_as_the_operator_and_the_iphone_app_only_reads(app, pool, settings) -> None:
    body = {"description": "Analiza PSV", "skill_md": "# PSV", "files": {"a.md": "x"}}

    async with rest(app, pool, settings, "terminal") as terminal:
        saved = await terminal.put("/skills/psv-us100", json=body)
        refused = await terminal.put("/skills/psv-us100", json={**body, "files": {"../a": "x"}})
    async with rest(app, pool, settings, "ios") as phone:
        listed = await phone.get("/skills")
        denied = await phone.delete("/skills/psv-us100")

    assert saved.json() == {"name": "psv-us100", "revision": 1, "created": True}
    assert refused.status_code == 422 and "../a" in refused.json()["reasons"][0]
    assert [s["author"] for s in listed.json()["skills"]] == ["operator"]
    assert denied.status_code == 403
