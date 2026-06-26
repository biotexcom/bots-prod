"""Lab test fixtures — real local Postgres via asyncpg.

The lab tables (`lab_sends`/`lab_events`) live in a NEW migration namespace, so
the shared `bots_test` DB only gains them once `run_migrations` has applied the
`lab` namespace. A session-scoped autouse fixture applies migrations idempotently
(advisory-locked, safe across xdist workers). `db_pool` aliases the session pool;
`cleanup_lab` truncates the lab tables FK-first between tests.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations

pytestmark = pytest.mark.xdist_group("call_bot_db")


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _apply_lab_migrations(test_pool: asyncpg.Pool) -> None:
    """Ensure the lab namespace is migrated into the shared test DB (idempotent)."""
    await run_migrations(test_pool)


@pytest_asyncio.fixture(loop_scope="session")
async def db_pool(test_pool: asyncpg.Pool) -> asyncpg.Pool:
    """Alias of the session asyncpg pool, for lab repo/migration tests."""
    return test_pool


async def _delete_lab_data(pool: asyncpg.Pool) -> None:
    """Delete lab test data in FK-safe order (events reference sends)."""
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM call_bot.lab_events")
        await conn.execute("DELETE FROM call_bot.lab_sends")


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_lab(db_pool: asyncpg.Pool) -> AsyncIterator[None]:
    """Clean lab tables before and after each test."""
    await _delete_lab_data(db_pool)
    yield
    await _delete_lab_data(db_pool)
