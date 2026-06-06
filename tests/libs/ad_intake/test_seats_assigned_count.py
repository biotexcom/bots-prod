"""Integration: seats report each manager's current status='assigned' count."""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from db.migrate import run_migrations  # noqa: E402
from libs.ad_intake import AdIntakeRepository  # noqa: E402


async def _mk_manager(
    pool: asyncpg.Pool, tg: int, *, receives: bool = True, active: bool = True
) -> None:
    await pool.execute(
        "INSERT INTO call_bot.managers"
        " (telegram_id, pseudonym, role, is_active, receives_ad_leads)"
        " VALUES ($1, $2, 'trainee', $3, $4)",
        tg,
        f"m{tg}",
        active,
        receives,
    )


async def _mk_assigned(pool: asyncpg.Pool, tg: int, n: int) -> None:
    for _ in range(n):
        await pool.execute(
            "INSERT INTO call_bot.contacts (status, assigned_to, assigned_at, source)"
            " VALUES ('assigned', $1, now(), 'telegram_ad')",
            tg,
        )


async def test_seats_report_assigned_count(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    await _mk_manager(test_pool, 5001)
    await _mk_assigned(test_pool, 5001, 3)
    async with test_pool.acquire() as conn:
        seats = await repo.get_ad_receiver_seats_on_conn(
            conn, pool_flag_column="receives_ad_leads", recency_source="telegram_ad"
        )
    seat = next(s for s in seats if s.telegram_id == 5001)
    assert seat.assigned_count == 3


async def test_seat_with_no_assigned_counts_zero(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    await _mk_manager(test_pool, 5002)
    async with test_pool.acquire() as conn:
        seats = await repo.get_active_seats_on_conn(conn, recency_source="telegram_ad")
    seat = next(s for s in seats if s.telegram_id == 5002)
    assert seat.assigned_count == 0


async def test_assigned_count_ignores_non_assigned_status(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # A processed contact (status='called') frees a slot — it must NOT count
    # toward the cap. Only status='assigned' rows count.
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    await _mk_manager(test_pool, 5003)
    await _mk_assigned(test_pool, 5003, 2)
    await test_pool.execute(
        "INSERT INTO call_bot.contacts (status, assigned_to, assigned_at, source)"
        " VALUES ('called', 5003, now(), 'telegram_ad')"
    )
    async with test_pool.acquire() as conn:
        seats = await repo.get_active_seats_on_conn(conn, recency_source="telegram_ad")
    seat = next(s for s in seats if s.telegram_id == 5003)
    assert seat.assigned_count == 2  # the 'called' row does not count
