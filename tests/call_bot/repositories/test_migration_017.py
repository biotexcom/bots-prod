"""Verify migration 017: managers.lab_id nullable column + partial index."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def test_lab_id_column_present_and_nullable(test_pool: asyncpg.Pool) -> None:
    row = await test_pool.fetchrow(
        """
        SELECT data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'call_bot'
          AND table_name = 'managers'
          AND column_name = 'lab_id'
        """
    )
    assert row is not None
    assert row["data_type"] == "bigint"
    assert row["is_nullable"] == "YES"
