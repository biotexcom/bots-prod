from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.repositories.contact_repo import ContactRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def test_create_contact_on_conn_persists_has_uz_phone(
    test_pool: asyncpg.Pool, _with_clean_db: None
) -> None:
    repo = ContactRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await repo.create_contact_on_conn(
            conn, name="t", telegram_id=42, has_uz_phone=True
        )
    val = await test_pool.fetchval(
        "SELECT has_uz_phone FROM call_bot.contacts WHERE id = $1", cid
    )
    assert val is True


def test_has_uz_phone_is_an_allowed_update_column() -> None:
    assert "has_uz_phone" in ContactRepository._ALLOWED_COLUMNS
