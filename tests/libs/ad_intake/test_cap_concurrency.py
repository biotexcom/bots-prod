"""Integration: advisory xact-lock serializes round-robin; parked leads recycle."""

from __future__ import annotations

import asyncio

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from db.migrate import run_migrations  # noqa: E402
from libs.ad_intake.channel import Channel  # noqa: E402
from libs.ad_intake.repo import AdIntakeRepository  # noqa: E402
from libs.ad_intake.service import IntakeService  # noqa: E402

_CH = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon="x")


async def _seed_pool_trainee_at_cap(pool: asyncpg.Pool, tid: int) -> int:
    await pool.execute(
        "INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active,"
        " receives_ad_leads) VALUES ($1,'m','trainee',true,true)",
        tid,
    )
    for _ in range(10):
        await pool.execute(
            "INSERT INTO call_bot.contacts (status, assigned_to, assigned_at, source)"
            " VALUES ('assigned',$1,now(),'telegram_ad')",
            tid,
        )
    return tid


async def test_concurrent_submits_alternate_over_full_pool(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # AD4: BOTH pool managers sit at the 10-cap — the cap no longer gates
    # intake, so the two concurrent submits BOTH assign (nothing parks), and
    # the advisory xact-lock serializes the read→assign section so round-robin
    # recency (max(assigned_at) updated inside the same transaction) makes the
    # second submit land on the OTHER manager.
    del cleanup_pg
    await run_migrations(test_pool)
    tid_a = await _seed_pool_trainee_at_cap(test_pool, 9001)
    tid_b = await _seed_pool_trainee_at_cap(test_pool, 9002)
    svc = IntakeService(AdIntakeRepository(test_pool))

    async def submit(phone: str) -> object:
        return await svc.submit(
            channel=_CH, name=None, age=None, phone_e164=phone, has_ad=True
        )

    await asyncio.gather(submit("+998901112201"), submit("+998901112202"))

    async with test_pool.acquire() as conn:
        per_manager = {
            tid: await conn.fetchval(
                "SELECT count(*) FROM call_bot.contacts"
                " WHERE assigned_to=$1 AND status='assigned'",
                tid,
            )
            for tid in (tid_a, tid_b)
        }
        parked = await conn.fetchval(
            "SELECT count(*) FROM call_bot.contacts"
            " WHERE status='new' AND assigned_to IS NULL AND source='telegram_ad'"
        )
    assert per_manager == {tid_a: 11, tid_b: 11}  # alternation, cap ignored
    assert parked == 0


async def test_parked_lead_is_picked_by_next_priority_build(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # A parked telegram_ad lead must be grabbed by assign_priority_batch
    # (status='new', assigned_to NULL, has_uz_phone gate satisfied).
    del cleanup_pg
    await run_migrations(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        await conn.execute(
            "INSERT INTO call_bot.contacts (status, assigned_to, source, has_uz_phone)"
            " VALUES ('new', NULL, 'telegram_ad', true)"
        )
    rows = await test_pool.fetch(
        "SELECT * FROM call_bot.assign_priority_batch($1, $2, $3)",
        9100,
        10,
        ["telegram_ad"],
    )
    assert len(rows) == 1
    assert rows[0]["assigned_to"] == 9100
