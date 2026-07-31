"""Verify migration 025: the digit-keyed phone lookups have backing indexes."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _index_names(pool: asyncpg.Pool) -> set[str]:
    rows = await pool.fetch(
        "SELECT indexname FROM pg_indexes WHERE schemaname = 'call_bot'"
    )
    return {r["indexname"] for r in rows}


class TestDigitLookupIndexes:
    async def test_live_phones_digit_index_exists(
        self, test_pool: asyncpg.Pool
    ) -> None:
        assert "idx_contact_phones_digits" in await _index_names(test_pool)

    async def test_trash_phones_digit_index_exists(
        self, test_pool: asyncpg.Pool
    ) -> None:
        assert "idx_contact_phones_trash_digits" in await _index_names(test_pool)
