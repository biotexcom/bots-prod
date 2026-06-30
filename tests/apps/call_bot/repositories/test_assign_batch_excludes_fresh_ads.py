"""Migration 016: the NORMAL batch step never hands out a FRESH ad lead."""

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.repositories.contact_repo import ContactRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_TG = 700101


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _insert(
    pool: asyncpg.Pool, *, source: str | None = None, called: bool = False
) -> int:
    cid: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, source, has_uz_phone) "
        "VALUES ('C', 'new', $1, true) RETURNING id",
        source,
    )
    if called:
        await pool.execute(
            "UPDATE call_bot.contacts SET ad_first_called_at = now() WHERE id = $1",
            cid,
        )
    return cid


async def test_fresh_ad_lead_excluded(test_pool: asyncpg.Pool) -> None:
    repo = ContactRepository(test_pool)
    fresh_ad = await _insert(test_pool, source="telegram_ad")
    picked = await repo.assign_batch(_TG, 50)
    assert fresh_ad not in {c.id for c in picked}


async def test_null_source_contact_still_assignable(test_pool: asyncpg.Pool) -> None:
    # Regression for the NULL trap: `NULL = ANY(...)` is NULL — without
    # coalesce the predicate would silently exclude the ENTIRE normal base.
    repo = ContactRepository(test_pool)
    plain = await _insert(test_pool, source=None)
    picked = await repo.assign_batch(_TG, 50)
    assert plain in {c.id for c in picked}


async def test_called_ad_lead_recycles_normally(test_pool: asyncpg.Pool) -> None:
    # Decision 6: once ad_first_called_at is set the lead is general-rotation.
    repo = ContactRepository(test_pool)
    called_ad = await _insert(test_pool, source="telegram_ad", called=True)
    picked = await repo.assign_batch(_TG, 50)
    assert called_ad in {c.id for c in picked}
