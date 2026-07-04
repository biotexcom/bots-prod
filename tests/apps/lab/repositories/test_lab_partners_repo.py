"""LabPartnersRepository — DB-backed lab registry rows (mig call_bot/019)."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.repositories.lab_partners_repo import LabPartnersRepository

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(loop_scope="session")
async def clean_partners(db_pool: asyncpg.Pool) -> None:
    await db_pool.execute("DELETE FROM call_bot.lab_partner_operators")
    await db_pool.execute("DELETE FROM call_bot.lab_partners")


async def _insert_partner(
    pool: asyncpg.Pool, *, name: str, is_active: bool = True
) -> int:
    lab_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_partners
            (name, address, language, group_id, board_topic_id, panel, is_active)
        VALUES ($1, 'Ташкент, ул. Лаборатории 1', 'uz', -100500, 77, 'full', $2)
        RETURNING id
        """,
        name,
        is_active,
    )
    return lab_id


async def test_active_filters_and_orders(
    db_pool: asyncpg.Pool, clean_partners: None
) -> None:
    repo = LabPartnersRepository(db_pool)
    first = await _insert_partner(db_pool, name="Zilola")
    await _insert_partner(db_pool, name="Dead lab", is_active=False)
    second = await _insert_partner(db_pool, name="DiaLab")
    rows = await repo.active()
    assert [r.id for r in rows] == [first, second]  # inactive gone, id order
    assert rows[0].name == "Zilola"
    assert rows[0].group_id == -100500
    assert rows[0].board_topic_id == 77
    assert rows[0].panel == "full"
    assert rows[0].language == "uz"
    assert rows[0].address == "Ташкент, ул. Лаборатории 1"


async def test_is_operator_only_for_registered_pair(
    db_pool: asyncpg.Pool, clean_partners: None
) -> None:
    repo = LabPartnersRepository(db_pool)
    lab_id = await _insert_partner(db_pool, name="Zilola")
    other_lab = await _insert_partner(db_pool, name="DiaLab")
    await db_pool.execute(
        """
        INSERT INTO call_bot.lab_partner_operators (lab_id, telegram_id)
        VALUES ($1, $2)
        """,
        lab_id,
        555,
    )
    assert await repo.is_operator(555, lab_id) is True
    assert await repo.is_operator(555, other_lab) is False
    assert await repo.is_operator(556, lab_id) is False
