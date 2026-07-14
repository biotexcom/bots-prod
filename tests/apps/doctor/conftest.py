"""Doctor test fixtures — real local Postgres via asyncpg.

The doctor tables live in the `call_bot` (registry) + `doctor` (work pair)
migration namespaces, which every per-worker DB already carries (cloned from the
pre-migrated template — see `tests/conftest.py::worker_db_url`). `db_pool`
aliases the session pool; `cleanup_doctor` truncates the doctor tables + the
contacts a case references, FK-first, between tests.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
import pytest_asyncio


@pytest_asyncio.fixture(loop_scope="session")
async def db_pool(test_pool: asyncpg.Pool) -> asyncpg.Pool:
    """Alias of the session asyncpg pool, for doctor repo tests."""
    return test_pool


async def _delete_doctor_data(pool: asyncpg.Pool) -> None:
    """Delete doctor test data in FK-safe order."""
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM call_bot.doctor_case_events")
        await conn.execute("DELETE FROM call_bot.doctor_cases")
        await conn.execute("DELETE FROM call_bot.doctor_nurse")
        await conn.execute("DELETE FROM call_bot.doctor_duties")
        await conn.execute("DELETE FROM call_bot.nurses")
        await conn.execute("DELETE FROM call_bot.doctor_partners")
        await conn.execute("DELETE FROM call_bot.doctor_groups")
        await conn.execute("DELETE FROM call_bot.contacts")


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_doctor(db_pool: asyncpg.Pool) -> AsyncIterator[None]:
    """Clean doctor tables before and after each test."""
    await _delete_doctor_data(db_pool)
    yield
    await _delete_doctor_data(db_pool)
