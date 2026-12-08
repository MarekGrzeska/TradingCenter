"""Skills: a name, a description and immutable revisions of `SKILL.md` with its text files. A save that changes nothing
answers with the revision that exists; one past any bound is refused whole, naming the file."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath
from typing import Literal

import asyncpg

Author = Literal["operator", "agent"]

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MAX_DESCRIPTION = 1024
MAX_FILE_BYTES = 256 * 1024
MAX_REVISION_BYTES = 2 * 1024 * 1024
MAX_PATH = 200
MAX_FILES = 100
MAIN = "SKILL.md"


class SkillRefused(ValueError):
    """A save or a delete this store will not do, with every reason; nothing was written."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


class SkillNotFound(LookupError):
    pass


@dataclass(frozen=True)
class SkillDraft:
    name: str
    description: str
    skill_md: str
    files: dict[str, str]


def _utf8_size(where: str, text: str, reasons: list[str]) -> int:
    try:
        encoded = text.encode("utf-8")
    except UnicodeEncodeError:
        reasons.append(f"{where} is not valid UTF-8 text")
        return 0
    if "\x00" in text:
        reasons.append(f"{where} holds a NUL character, which only a binary file does")
    if len(encoded) > MAX_FILE_BYTES:
        reasons.append(f"{where} is {len(encoded)} bytes; a file of a skill may be at most {MAX_FILE_BYTES}")
    return len(encoded)


def path_problem(path: str) -> str | None:
    """Why `path` cannot be a file of a skill, or `None`: relative, inside the skill's directory, plain separators."""
    if not path or len(path) > MAX_PATH:
        return f"the path '{path[:MAX_PATH]}' is empty or longer than {MAX_PATH} characters"
    if "\\" in path or path.startswith("/") or any(c in path for c in "\x00\r\n"):
        return f"the path '{path}' must be relative and use / as its separator"
    parts = PurePosixPath(path).parts
    if any(part in {"", ".", ".."} for part in path.split("/")) or not parts:
        return f"the path '{path}' leaves the skill's directory or has an empty segment"
    if path == MAIN:
        return f"{MAIN} is the skill's own text, not one of its files"
    return None


def check(draft: SkillDraft) -> list[str]:
    """Every reason `draft` cannot be saved; empty when it can."""
    reasons: list[str] = []
    if not NAME.match(draft.name):
        reasons.append(
            f"the name {draft.name!r} must be lower-case letters, digits and hyphens, at most 64, starting with a letter or digit"
        )
    if not draft.description.strip() or len(draft.description) > MAX_DESCRIPTION:
        reasons.append(f"the description must be non-empty and at most {MAX_DESCRIPTION} characters")
    if not draft.skill_md.strip():
        reasons.append(f"{MAIN} is empty")
    if len(draft.files) > MAX_FILES:
        reasons.append(f"a skill may have at most {MAX_FILES} files; this one has {len(draft.files)}")
    total = _utf8_size(MAIN, draft.skill_md, reasons)
    for path, content in sorted(draft.files.items()):
        problem = path_problem(path)
        if problem:
            reasons.append(problem)
            continue
        total += _utf8_size(path, content, reasons)
    if total > MAX_REVISION_BYTES:
        reasons.append(f"the revision is {total} bytes; a skill may be at most {MAX_REVISION_BYTES} in all")
    return reasons


def content_hash(skill_md: str, files: dict[str, str]) -> str:
    canonical = json.dumps({"skill_md": skill_md, "files": dict(sorted(files.items()))}, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def size_of(skill_md: str, files: dict[str, str]) -> int:
    return len(skill_md.encode("utf-8")) + sum(len(c.encode("utf-8")) for c in files.values())


@dataclass(frozen=True)
class Revision:
    name: str
    description: str
    n: int
    skill_md: str
    files: dict[str, str]
    author: str
    created_at: datetime
    size_bytes: int


@dataclass(frozen=True)
class Saved:
    revision: int
    created: bool


async def save(conn: asyncpg.Connection, draft: SkillDraft, author: Author) -> Saved:
    """A new revision, or the newest one when nothing in the text or the files changed. The description is the skill's,
    not a revision's, and is updated in place."""
    reasons = check(draft)
    if reasons:
        raise SkillRefused(reasons)
    digest = content_hash(draft.skill_md, draft.files)
    async with conn.transaction():
        skill_id = await conn.fetchval(
            """
            INSERT INTO skills (name, description) VALUES ($1, $2)
            ON CONFLICT (name) DO UPDATE SET description = EXCLUDED.description,
                updated_at = CASE WHEN skills.description = EXCLUDED.description THEN skills.updated_at ELSE now() END
            RETURNING id
            """,
            draft.name,
            draft.description,
        )
        # Serialises two saves of one skill, so they cannot both take the same next number.
        await conn.execute("SELECT 1 FROM skills WHERE id = $1 FOR UPDATE", skill_id)
        latest = await conn.fetchrow(
            "SELECT n, content_hash FROM skill_revisions WHERE skill_id = $1 ORDER BY n DESC LIMIT 1", skill_id
        )
        if latest is not None and latest["content_hash"] == digest:
            return Saved(revision=latest["n"], created=False)
        n = 1 if latest is None else latest["n"] + 1
        await conn.execute(
            """
            INSERT INTO skill_revisions (skill_id, n, skill_md, content_hash, size_bytes, author)
            VALUES ($1, $2, $3, $4, $5, $6)
            """,
            skill_id,
            n,
            draft.skill_md,
            digest,
            size_of(draft.skill_md, draft.files),
            author,
        )
        if draft.files:
            await conn.executemany(
                "INSERT INTO skill_files (skill_id, n, path, content) VALUES ($1, $2, $3, $4)",
                [(skill_id, n, path, content) for path, content in sorted(draft.files.items())],
            )
        await conn.execute("UPDATE skills SET updated_at = now() WHERE id = $1", skill_id)
        return Saved(revision=n, created=True)


async def listing(conn: asyncpg.Connection) -> list[asyncpg.Record]:
    """Every skill with its newest revision's number, author, time, size and file count — never a text."""
    return await conn.fetch(
        """
        SELECT s.name, s.description, s.updated_at, r.n AS latest_revision, r.author, r.created_at, r.size_bytes,
               (SELECT count(*) FROM skill_files f WHERE f.skill_id = s.id AND f.n = r.n) AS files,
               (SELECT array_agg(a.name ORDER BY a.name) FROM automations a WHERE a.skill_name = s.name) AS used_by
        FROM skills s
        JOIN LATERAL (
            SELECT n, author, created_at, size_bytes FROM skill_revisions WHERE skill_id = s.id ORDER BY n DESC LIMIT 1
        ) r ON true
        ORDER BY s.name
        """
    )


async def revisions(conn: asyncpg.Connection, name: str) -> list[asyncpg.Record]:
    rows = await conn.fetch(
        """
        SELECT r.n, r.author, r.created_at, r.size_bytes, r.content_hash
        FROM skill_revisions r JOIN skills s ON s.id = r.skill_id
        WHERE s.name = $1 ORDER BY r.n DESC
        """,
        name,
    )
    if not rows:
        raise SkillNotFound(name)
    return rows


async def read(conn: asyncpg.Connection, name: str, n: int | None = None) -> Revision:
    """One revision whole — the newest when `n` is not given."""
    row = await conn.fetchrow(
        """
        SELECT s.id, s.name, s.description, r.n, r.skill_md, r.author, r.created_at, r.size_bytes
        FROM skills s JOIN skill_revisions r ON r.skill_id = s.id
        WHERE s.name = $1 AND ($2::integer IS NULL OR r.n = $2)
        ORDER BY r.n DESC LIMIT 1
        """,
        name,
        n,
    )
    if row is None:
        raise SkillNotFound(name if n is None else f"{name} revision {n}")
    files = await conn.fetch(
        "SELECT path, content FROM skill_files WHERE skill_id = $1 AND n = $2 ORDER BY path", row["id"], row["n"]
    )
    return Revision(
        name=row["name"],
        description=row["description"],
        n=row["n"],
        skill_md=row["skill_md"],
        files={f["path"]: f["content"] for f in files},
        author=row["author"],
        created_at=row["created_at"],
        size_bytes=row["size_bytes"],
    )


async def delete(conn: asyncpg.Connection, name: str) -> None:
    """Gone with every revision — unless an automation names it; the refusal names them. Runs keep the name and number
    they copied."""
    async with conn.transaction():
        found = await conn.fetchval("SELECT id FROM skills WHERE name = $1 FOR UPDATE", name)
        if found is None:
            raise SkillNotFound(name)
        users = await conn.fetch("SELECT name FROM automations WHERE skill_name = $1 ORDER BY name", name)
        if users:
            raise SkillRefused(
                [f"the skill {name} is used by the automation(s) {', '.join(u['name'] for u in users)}; change them first"]
            )
        await conn.execute("DELETE FROM skills WHERE id = $1", found)
