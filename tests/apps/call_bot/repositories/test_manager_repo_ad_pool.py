"""ManagerRepository.get_ad_pool_sources — AD4 priority-step gate reader."""

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.repositories.manager_repo import ManagerRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _seed_manager(
    pool: asyncpg.Pool, tg: int, *, flag: bool, active: bool = True
) -> None:
    await pool.execute(
        "INSERT INTO call_bot.managers"
        " (telegram_id, pseudonym, role, is_active, receives_ad_leads)"
        " VALUES ($1, 'T', 'trainee', $2, $3)"
        " ON CONFLICT (telegram_id) DO UPDATE"
        " SET is_active = $2, receives_ad_leads = $3",
        tg,
        active,
        flag,
    )


async def test_flagged_manager_gets_telegram_source(test_pool: asyncpg.Pool) -> None:
    await _seed_manager(test_pool, 700201, flag=True)
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(700201) == frozenset({"telegram_ad"})


async def test_unflagged_manager_gets_empty(test_pool: asyncpg.Pool) -> None:
    await _seed_manager(test_pool, 700202, flag=False)
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(700202) == frozenset()


async def test_inactive_flagged_manager_gets_empty(test_pool: asyncpg.Pool) -> None:
    await _seed_manager(test_pool, 700203, flag=True, active=False)
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(700203) == frozenset()


async def test_unknown_manager_gets_empty(test_pool: asyncpg.Pool) -> None:
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(799999) == frozenset()
