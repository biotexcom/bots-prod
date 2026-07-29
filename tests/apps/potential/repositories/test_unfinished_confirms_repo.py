"""fix-2 §4.11 — the ✅-in-flight trace round-trips against the real DB."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import asyncpg
import pytest

from apps.potential.repositories.unfinished_confirms_repo import (
    UnfinishedConfirmsRepo,
)

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_girl(
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> int:
    await make_manager(telegram_id=8600100901, pseudonym="Malika")
    return await make_contact(id=9101, assigned_to=8600100901)


async def test_insert_then_stale_finds_the_trace(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    contact_id = await _seed_girl(make_manager, make_contact)
    repo = UnfinishedConfirmsRepo(pg_pool)
    row_id = await repo.insert(
        contact_id=contact_id,
        manager_id=8600100901,
        facts={"appointment_date": "2026-08-04", "lab_id": 7},
        confirm_msg_id=555,
    )
    [row] = await repo.stale(0)
    assert row.id == row_id
    assert row.contact_id == contact_id
    assert row.manager_id == 8600100901
    assert row.facts == {"appointment_date": "2026-08-04", "lab_id": 7}
    assert row.confirm_msg_id == 555


async def test_delete_closes_the_trace(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    contact_id = await _seed_girl(make_manager, make_contact)
    repo = UnfinishedConfirmsRepo(pg_pool)
    row_id = await repo.insert(
        contact_id=contact_id,
        manager_id=8600100901,
        facts=None,
        confirm_msg_id=1,
    )
    await repo.delete(row_id)
    assert await repo.stale(0) == []


async def test_a_fresh_trace_is_not_stale(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    """The startup sweep must not page a confirm that is merely in flight."""
    contact_id = await _seed_girl(make_manager, make_contact)
    repo = UnfinishedConfirmsRepo(pg_pool)
    await repo.insert(
        contact_id=contact_id,
        manager_id=8600100901,
        facts=None,
        confirm_msg_id=2,
    )
    assert await repo.stale(3600) == []


async def test_a_deleted_girl_takes_her_traces_with_her(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    """ON DELETE CASCADE — a trace must never outlive its contact."""
    contact_id = await _seed_girl(make_manager, make_contact)
    repo = UnfinishedConfirmsRepo(pg_pool)
    await repo.insert(
        contact_id=contact_id,
        manager_id=8600100901,
        facts=None,
        confirm_msg_id=3,
    )
    await pg_pool.execute(
        "DELETE FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert await repo.stale(0) == []
