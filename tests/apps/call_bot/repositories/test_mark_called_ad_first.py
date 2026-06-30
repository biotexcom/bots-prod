"""ad_first_called_at is set once on the first real call, never overwritten."""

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


async def _new_ad_contact(pool: asyncpg.Pool) -> int:
    cid: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, source) "
        "VALUES ('Ad', 'assigned', 'telegram_ad') RETURNING id"
    )
    return cid


async def test_mark_called_sets_ad_first_called_at_once(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactRepository(test_pool)
    contact_id = await _new_ad_contact(test_pool)

    await repo.mark_called(contact_id, "NOANSWER", cause=16)
    first = await test_pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert first is not None

    await repo.mark_called(contact_id, "ANSWER", cause=16)
    second = await test_pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert second == first  # COALESCE: not overwritten


async def test_mark_called_batch_sets_ad_first_called_at(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactRepository(test_pool)
    contact_id = await _new_ad_contact(test_pool)

    await repo.mark_called_batch([(contact_id, "NOANSWER", 16)])
    val = await test_pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert val is not None


async def test_mark_called_batch_does_not_overwrite_ad_first_called_at(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactRepository(test_pool)
    contact_id = await _new_ad_contact(test_pool)

    await repo.mark_called_batch([(contact_id, "NOANSWER", 16)])
    first = await test_pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )

    await repo.mark_called_batch([(contact_id, "ANSWER", 16)])
    second = await test_pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert second == first  # COALESCE in the batch SQL: written once, never overwritten
