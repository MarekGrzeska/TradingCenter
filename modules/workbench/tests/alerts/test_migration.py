"""`0010` fills two columns of rows it did not write — every fire ever stored — so it is walked over a database that has
some, and back."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator

import asyncpg
import pytest
from alembic import command
from tc_runtime.db import asyncpg_dsn, sqlalchemy_url
from tc_runtime.migrate import alembic_config

from alerts.runtime import MIGRATIONS

pytestmark = pytest.mark.db

RULE = (
    "INSERT INTO rules (name, kind, destination, template, cooldown_seconds, mode, created_by, {source}) "
    "VALUES ($1, '{kind}', 'phone', '{{text}}', 0, 'repeat', 'operator', {values}) RETURNING id"
)


@pytest.fixture
async def old_database(postgres_url: str) -> AsyncIterator[str]:
    """A database of its own at `0009`, with a value rule's fire and an event rule's fire about a finished run."""
    name = f"old_{uuid.uuid4().hex[:12]}"
    admin = await asyncpg.connect(asyncpg_dsn(postgres_url))
    try:
        await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()
    url = postgres_url.rsplit("/", 1)[0] + "/" + name
    # In a thread because alembic's env.py drives its async engine with `asyncio.run`, which refuses to nest.
    await asyncio.to_thread(command.upgrade, alembic_config(MIGRATIONS, sqlalchemy_url(url)), "0009")
    conn = await asyncpg.connect(asyncpg_dsn(url))
    try:
        await conn.execute("INSERT INTO event_types (name, description, schema) VALUES ('run.finished', 'd', '{}')")
        value_rule = await conn.fetchval(
            RULE.format(
                kind="condition",
                source="tool_name, arguments, field_path, comparison, threshold, poll_interval_seconds",
                values="'get_last_price', '{\"symbol\": \"US100\", \"resolution\": \"M5\"}', 'close', 'gt', 1, 60",
            ),
            "US100 over 21000",
        )
        event_rule = await conn.fetchval(RULE.format(kind="event", source="event_type", values="'run.finished'"), "Runs")
        event = await conn.fetchval(
            "INSERT INTO events (type, source_key, attributes, text) VALUES ('run.finished', 'r1', '{\"artifact_id\": 5}', 'x') "
            "RETURNING id"
        )
        await conn.execute("INSERT INTO fires (rule_id, state, text) VALUES ($1, 'delivered', 'a')", value_rule)
        await conn.execute("INSERT INTO fires (rule_id, event_id, state, text) VALUES ($1, $2, 'delivered', 'b')", event_rule, event)
    finally:
        await conn.close()
    yield url
    admin = await asyncpg.connect(asyncpg_dsn(postgres_url))
    try:
        await admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
    finally:
        await admin.close()


async def test_old_fires_get_their_rules_name_and_place_and_outlive_the_rule(old_database: str) -> None:
    config = alembic_config(MIGRATIONS, sqlalchemy_url(old_database))

    await asyncio.to_thread(command.upgrade, config, "head")

    conn = await asyncpg.connect(asyncpg_dsn(old_database))
    try:
        rows = await conn.fetch("SELECT text, rule_name, target FROM fires ORDER BY id")
        assert [tuple(row) for row in rows] == [
            ("a", "US100 over 21000", "tradingcenter://chart/US100?interval=M5"),
            ("b", "Runs", "tradingcenter://artifacts/5"),
        ]
        await conn.execute("DELETE FROM rules WHERE name = 'Runs'")
        assert await conn.fetchval("SELECT count(*) FROM fires") == 2
    finally:
        await conn.close()

    await asyncio.to_thread(command.downgrade, config, "0009")

    conn = await asyncpg.connect(asyncpg_dsn(old_database))
    try:
        assert await conn.fetchval("SELECT count(*) FROM fires") == 1
    finally:
        await conn.close()
