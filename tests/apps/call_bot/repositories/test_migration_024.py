"""Verify migration 024: the per-contact phone cap is 10, not 5."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _insert_phone(pool: asyncpg.Pool, contact_id: int, phone: str) -> None:
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
        contact_id,
        phone,
    )


class TestPhoneLimitTrigger:
    async def test_ten_phones_fit_on_one_contact(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        contact = await create_test_contact_pg(test_pool)

        for n in range(10):
            await _insert_phone(test_pool, contact.id, f"99890000{n:04d}")

        stored = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contact_phones WHERE contact_id = $1",
            contact.id,
        )
        assert stored == 10

    async def test_the_eleventh_phone_is_refused(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        for n in range(10):
            await _insert_phone(test_pool, contact.id, f"99890000{n:04d}")

        with pytest.raises(asyncpg.RaiseError, match="Maximum 10 phones per contact"):
            await _insert_phone(test_pool, contact.id, "998900009999")
