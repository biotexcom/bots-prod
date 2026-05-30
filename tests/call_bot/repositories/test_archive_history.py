"""get_archive_history_by_contact returns newest reason + true total count."""

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_TRASH_ID_BASE = 900_000


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _live_contact_with_phone(pool: asyncpg.Pool, phone: str) -> int:
    cid = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('Live','new') RETURNING id"
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        cid,
        phone,
    )
    return cid


async def _trash_record(
    pool: asyncpg.Pool, trash_id: int, phone: str, reason: str
) -> None:
    # contacts_trash.id has no auto-default (migration 005 preserves the
    # original contact id), so supply an explicit unique id here.
    await pool.execute(
        "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by)"
        " VALUES ($1, 'Old', $2, 1)",
        trash_id,
        reason,
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones_trash (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        trash_id,
        phone,
    )


async def test_returns_newest_reason_and_count(test_pool: asyncpg.Pool) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998901112233"
    cid = await _live_contact_with_phone(test_pool, phone)
    await _trash_record(test_pool, _TRASH_ID_BASE + 1, phone, "wrong_gender")
    await _trash_record(test_pool, _TRASH_ID_BASE + 2, phone, "rejected")  # newest

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.count == 2
    assert history.reason == "rejected"


async def test_returns_none_when_no_trash(test_pool: asyncpg.Pool) -> None:
    repo = ContactPhoneRepository(test_pool)
    cid = await _live_contact_with_phone(test_pool, "998900000000")
    assert await repo.get_archive_history_by_contact(cid) is None
