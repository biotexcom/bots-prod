"""lab-one §4.22 — phones are DIGITS ONLY, forever (owner 2026-08-03).

The identity search keys on digits, and a number stored two ways is a duplicate
nobody can see. Migration 026 makes that impossible by construction, in the one
order that is safe (Clarify C4): teach the SOLE WRITER first, clean the data
second, add the wall third — a bare CHECK added first would turn the next
manager card-save into a hard INSERT failure.
"""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _contact(pool: asyncpg.Pool, name: str = "Digits Girl") -> int:
    cid: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ($1) RETURNING id", name
    )
    return cid


async def test_the_writer_stores_digits_even_when_given_a_plus(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """The Mini App composes dial + digits, so «+998…» is what actually arrives.
    The RPC normalises it — that is what makes the wall safe to add at all."""
    cid = await _contact(test_pool)

    await test_pool.execute(
        "SELECT call_bot.replace_contact_phones($1, $2)",
        cid,
        [{"phone": "+998901234567", "is_primary": True}],
    )

    stored = await test_pool.fetchval(
        "SELECT phone FROM call_bot.contact_phones WHERE contact_id = $1", cid
    )
    assert stored == "998901234567"


async def test_formatting_of_every_shape_collapses_to_the_same_digits(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _contact(test_pool)

    await test_pool.execute(
        "SELECT call_bot.replace_contact_phones($1, $2)",
        cid,
        [{"phone": "+998 (90) 123-45-67"}],
    )

    stored = await test_pool.fetchval(
        "SELECT phone FROM call_bot.contact_phones WHERE contact_id = $1", cid
    )
    assert stored == "998901234567"


async def test_two_spellings_of_one_number_stay_ONE_row(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """The digit-keyed dedup (014) and the wall agree — the same number typed
    two ways is one phone, not two."""
    cid = await _contact(test_pool)

    await test_pool.execute(
        "SELECT call_bot.replace_contact_phones($1, $2)",
        cid,
        [{"phone": "+998901234567"}, {"phone": "998901234567"}],
    )

    rows = await test_pool.fetch(
        "SELECT phone FROM call_bot.contact_phones WHERE contact_id = $1", cid
    )
    assert [r["phone"] for r in rows] == ["998901234567"]


async def test_a_direct_insert_of_a_formatted_phone_is_REFUSED(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """The wall itself: no future writer can smuggle a «+» back in."""
    cid = await _contact(test_pool)

    with pytest.raises(asyncpg.CheckViolationError):
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone, country_code) "
            "VALUES ($1, '+998901234567', 'UZ')",
            cid,
        )


async def test_the_trash_table_carries_the_same_wall(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # The wall on the trash table is reached through its own INSERT — build the
    # parent row the way move_to_trash does (surrogate id + a reason).
    trash_id = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by) "
        "VALUES ((SELECT COALESCE(max(id), 0) + 1 FROM call_bot.contacts_trash), "
        "'Gone', 'test', 1) RETURNING id"
    )
    with pytest.raises(asyncpg.CheckViolationError):
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones_trash "
            "(contact_trash_id, phone, country_code) "
            "VALUES ($1, '+998901234567', 'UZ')",
            trash_id,
        )


async def test_move_to_trash_carries_digits_across(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """move_to_trash copies `phone` straight from contact_phones, which the wall
    constrains — so the trash copy is digits by construction, with no change to
    that function."""
    cid = await _contact(test_pool, "Trashed Girl")
    await test_pool.execute(
        "SELECT call_bot.replace_contact_phones($1, $2)",
        cid,
        [{"phone": "+998901112233"}],
    )

    await test_pool.execute(
        "SELECT call_bot.move_to_trash($1, $2, $3)", cid, "test", 1
    )

    stored = await test_pool.fetchval(
        "SELECT phone FROM call_bot.contact_phones_trash ORDER BY id DESC LIMIT 1"
    )
    assert stored == "998901112233"
