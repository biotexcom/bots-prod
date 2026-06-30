"""assign_priority_batch picks fresh ad leads only, freshest-first."""

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.repositories.contact_repo import ContactRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_TG = 700001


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


async def test_picks_only_fresh_ad_leads(test_pool: asyncpg.Pool) -> None:
    repo = ContactRepository(test_pool)
    fresh = await _insert(test_pool, source="telegram_ad")
    plain = await _insert(test_pool, source=None)
    called_ad = await _insert(test_pool, source="telegram_ad", called=True)

    picked = await repo.assign_priority_batch(_TG, 10, frozenset({"telegram_ad"}))
    ids = {c.id for c in picked}

    assert fresh in ids
    assert plain not in ids
    assert called_ad not in ids
    assert all(c.assigned_to == _TG for c in picked)


async def test_freshest_first(test_pool: asyncpg.Pool) -> None:
    repo = ContactRepository(test_pool)
    older = await _insert(test_pool, source="telegram_ad")
    newer = await _insert(test_pool, source="telegram_ad")

    picked = await repo.assign_priority_batch(_TG, 10, frozenset({"telegram_ad"}))
    ids = [c.id for c in picked if c.id in {older, newer}]
    assert ids == [newer, older]  # freshest (highest id) first
