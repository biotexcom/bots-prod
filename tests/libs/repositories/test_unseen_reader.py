"""PgUnseenLabCounts (1d Task 22 / §D-4.8): girls-with-unseen per manager —
the 💎 tab badge source. CTE form over the partner-msgs partial index."""

from __future__ import annotations

import asyncpg
import pytest

from db.migrate import run_migrations
from libs.repositories.unseen_lab_messages import PgUnseenLabCounts
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_MANAGER = 555002


async def _girl(pool: asyncpg.Pool, name: str) -> int:
    contact = await create_test_contact_pg(pool, name=name)
    await pool.execute(
        "UPDATE call_bot.contacts SET assigned_to=$1 WHERE id=$2",
        _MANAGER,
        contact.id,
    )
    return contact.id


async def _lab_msg(pool: asyncpg.Pool, contact_id: int) -> int:
    return int(await pool.fetchval(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, 'lab_message', $2, 0)
        RETURNING id
        """,
        contact_id,
        {"direction": "lab", "section": "analyses", "text_uz": "x"},
    ))


async def _seen(pool: asyncpg.Pool, contact_id: int, up_to: int) -> None:
    await pool.execute(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, 'partner_messages_seen', $2, 77)
        """,
        contact_id,
        {"section": "analyses", "up_to_event_id": up_to},
    )


async def test_counts_girls_with_unseen(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    await run_migrations(test_pool)
    girl_a = await _girl(test_pool, "A")
    girl_b = await _girl(test_pool, "B")
    await _girl(test_pool, "C")  # no messages
    await _lab_msg(test_pool, girl_a)
    await _lab_msg(test_pool, girl_a)  # 2 msgs, still ONE girl
    await _lab_msg(test_pool, girl_b)

    reader = PgUnseenLabCounts(test_pool)
    assert await reader.girls_with_unseen(_MANAGER) == 2


async def test_seen_marker_clears_girl(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    await run_migrations(test_pool)
    girl_a = await _girl(test_pool, "A")
    girl_b = await _girl(test_pool, "B")
    m1 = await _lab_msg(test_pool, girl_a)
    await _lab_msg(test_pool, girl_b)
    await _seen(test_pool, girl_a, m1)

    reader = PgUnseenLabCounts(test_pool)
    assert await reader.girls_with_unseen(_MANAGER) == 1


async def test_other_managers_girls_not_counted(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    await run_migrations(test_pool)
    other = await create_test_contact_pg(test_pool, name="Чужая")
    await test_pool.execute(
        "UPDATE call_bot.contacts SET assigned_to=999 WHERE id=$1", other.id
    )
    await _lab_msg(test_pool, other.id)

    reader = PgUnseenLabCounts(test_pool)
    assert await reader.girls_with_unseen(_MANAGER) == 0


async def _doctor_msg(pool: asyncpg.Pool, contact_id: int) -> int:
    return int(await pool.fetchval(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, 'doctor_message', $2, 0)
        RETURNING id
        """,
        contact_id,
        {"direction": "doctor", "section": "doctor", "text_ru": "x"},
    ))


async def test_doctor_section_counts_and_item_seen_subtracts(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """f7: a doctor-section message lights the badge; a per-item seen row
    (Clarify 1) clears exactly its item while the watermark stays legacy."""
    await run_migrations(test_pool)
    girl = await _girl(test_pool, "D")
    m1 = await _doctor_msg(test_pool, girl)
    m2 = await _doctor_msg(test_pool, girl)
    reader = PgUnseenLabCounts(test_pool)
    assert await reader.girls_with_unseen(_MANAGER) == 1
    # item-seen one of the two → still unread (the other item remains)
    await test_pool.execute(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, 'partner_messages_seen', $2, 77)
        """,
        girl,
        {"section": "doctor", "seen_event_ids": [m2]},
    )
    assert await reader.girls_with_unseen(_MANAGER) == 1
    # item-seen the remaining one → the girl clears
    await test_pool.execute(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, 'partner_messages_seen', $2, 77)
        """,
        girl,
        {"section": "doctor", "seen_event_ids": [m1]},
    )
    assert await reader.girls_with_unseen(_MANAGER) == 0
