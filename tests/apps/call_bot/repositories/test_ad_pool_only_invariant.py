"""AD4 invariant: fresh ad leads reach POOL managers only (both gates)."""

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


async def _insert(pool: asyncpg.Pool, *, source: str | None = None) -> int:
    cid: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, source, has_uz_phone) "
        "VALUES ('C', 'new', $1, true) RETURNING id",
        source,
    )
    return cid


async def test_parked_fresh_ad_lead_unreachable_by_non_pool_manager(
    test_pool: asyncpg.Pool,
) -> None:
    # Parked lead (status new, assigned_to NULL). Non-pool manager builds:
    # gate (a) skips her priority step; gate (b) keeps it out of assign_batch.
    fresh_ad = await _insert(test_pool, source="telegram_ad")
    picked = await ContactRepository(test_pool).assign_batch(700301, 50)
    assert fresh_ad not in {c.id for c in picked}
    row = await test_pool.fetchrow(
        "SELECT status, assigned_to FROM call_bot.contacts WHERE id = $1", fresh_ad
    )
    assert row["status"] == "new" and row["assigned_to"] is None


async def test_pool_manager_priority_step_drains_parked_lead(
    test_pool: asyncpg.Pool,
) -> None:
    fresh_ad = await _insert(test_pool, source="telegram_ad")
    picked = await ContactRepository(test_pool).assign_priority_batch(
        700302, 10, frozenset({"telegram_ad"})
    )
    assert fresh_ad in {c.id for c in picked}
