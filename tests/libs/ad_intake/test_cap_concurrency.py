"""Integration: advisory xact-lock makes count→assign atomic; parked leads recycle."""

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

_CH = Channel(
    source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="x"
)


async def _seed_trainee_at_9(pool: asyncpg.Pool, tid: int = 9001) -> int:
    await pool.execute(
        "INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active,"
        " receives_ad_leads) VALUES ($1,'m','trainee',true,true)",
        tid,
    )
    for _ in range(9):
        await pool.execute(
            "INSERT INTO call_bot.contacts (status, assigned_to, assigned_at, source)"
            " VALUES ('assigned',$1,now(),'telegram_ad')",
            tid,
        )
    return tid


async def test_two_concurrent_submits_never_exceed_cap(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    tid = await _seed_trainee_at_9(test_pool)
    svc = IntakeService(AdIntakeRepository(test_pool))

    async def submit(phone: str) -> object:
        return await svc.submit(
            channel=_CH, name=None, age=None, phone_e164=phone, has_ad=True
        )

    await asyncio.gather(submit("+998901112201"), submit("+998901112202"))

    async with test_pool.acquire() as conn:
        assigned = await conn.fetchval(
            "SELECT count(*) FROM call_bot.contacts"
            " WHERE assigned_to=$1 AND status='assigned'",
            tid,
        )
        parked = await conn.fetchval(
            "SELECT count(*) FROM call_bot.contacts"
            " WHERE status='new' AND assigned_to IS NULL AND source='telegram_ad'"
        )
    assert assigned == 10  # exactly the cap, never 11
    assert parked == 1  # the loser was parked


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
