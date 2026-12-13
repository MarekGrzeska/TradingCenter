"""The one migration of this package that rewrites rows rather than only adding columns: `0008` gives every strategy that
existed before it the origin of its first revision's author."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from urllib.parse import urlparse, urlunparse

import asyncpg
import pytest
from tc_runtime.db import asyncpg_dsn, sqlalchemy_url

from strategies.runtime import MIGRATIONS

pytestmark = pytest.mark.db


@pytest.fixture
async def empty_database_url(postgres_url: str) -> AsyncIterator[str]:
    name = f"empty_{uuid.uuid4().hex[:12]}"
    admin = await asyncpg.connect(asyncpg_dsn(postgres_url))
    try:
        await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()
    yield urlunparse(urlparse(postgres_url)._replace(path=f"/{name}"))
    admin = await asyncpg.connect(asyncpg_dsn(postgres_url))
    try:
        await admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
    finally:
        await admin.close()


async def test_strategies_saved_before_labels_take_their_origin_from_the_first_revision(empty_database_url: str) -> None:
    from alembic import command
    from tc_runtime.migrate import alembic_config

    # In a thread: alembic's env.py drives its async engine with `asyncio.run`, which refuses to nest.
    config = alembic_config(MIGRATIONS, sqlalchemy_url(empty_database_url))
    await asyncio.to_thread(command.upgrade, config, "0007")
    conn = await asyncpg.connect(asyncpg_dsn(empty_database_url))
    try:
        for name, authors in (("by the agent", ["agent", "operator"]), ("by hand", ["operator", "agent"])):
            sid = await conn.fetchval("INSERT INTO strategies (name) VALUES ($1) RETURNING id", name)
            for n, author in enumerate(authors, start=1):
                await conn.execute(
                    "INSERT INTO strategy_revisions (strategy_id, n, document, content_hash, schema_version, author) "
                    "VALUES ($1, $2, $3::jsonb, $4, 1, $5)",
                    sid, n, json.dumps({"n": n}), f"h{n}", author,
                )

        await asyncio.to_thread(command.upgrade, config, "head")

        rows = await conn.fetch("SELECT name, origin, status, tags, label_group FROM strategies ORDER BY id")
        assert [(r["name"], r["origin"]) for r in rows] == [("by the agent", "agent"), ("by hand", "operator")]
        assert {(r["status"], tuple(r["tags"]), r["label_group"]) for r in rows} == {("new", (), None)}

        # And down and up again: a downgrade nobody can reverse is a one-way door.
        await asyncio.to_thread(command.downgrade, config, "0007")
        await asyncio.to_thread(command.upgrade, config, "head")
    finally:
        await conn.close()
