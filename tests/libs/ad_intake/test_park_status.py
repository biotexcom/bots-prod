"""Integration: unassigned ad leads are parked as status='new' (recyclable)."""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from db.migrate import run_migrations  # noqa: E402
from libs.ad_intake import AdIntakeRepository  # noqa: E402


async def test_create_parks_as_new_when_unassigned(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await repo.create_ad_contact_on_conn(
            conn,
            name=None,
            age=None,
            source="telegram_ad",
            assigned_to=None,
            has_uz_phone=True,
        )
        row = await conn.fetchrow(
            "SELECT status, assigned_to, assigned_at"
            " FROM call_bot.contacts WHERE id=$1",
            cid,
        )
    assert row is not None
    assert row["status"] == "new"
    assert row["assigned_to"] is None
    assert row["assigned_at"] is None


async def test_create_assigns_when_seated(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        await conn.execute(
            "INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active)"
            " VALUES (7001, 'm', 'trainee', true)"
        )
        cid = await repo.create_ad_contact_on_conn(
            conn,
            name=None,
            age=None,
            source="telegram_ad",
            assigned_to=7001,
            has_uz_phone=True,
        )
        row = await conn.fetchrow(
            "SELECT status, assigned_to, assigned_at"
            " FROM call_bot.contacts WHERE id=$1",
            cid,
        )
    assert row is not None
    assert row["status"] == "assigned"
    assert row["assigned_to"] == 7001
    assert row["assigned_at"] is not None


async def test_refresh_parks_as_new_when_unassigned(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await conn.fetchval(
            "INSERT INTO call_bot.contacts (status, source)"
            " VALUES ('called','telegram_ad') RETURNING id"
        )
        await repo.refresh_ad_contact_on_conn(
            conn, cid, source="telegram_ad", assigned_to=None
        )
        row = await conn.fetchrow(
            "SELECT status, assigned_to, assigned_at"
            " FROM call_bot.contacts WHERE id=$1",
            cid,
        )
    assert row is not None
    assert row["status"] == "new"
    assert row["assigned_to"] is None
    assert row["assigned_at"] is None
