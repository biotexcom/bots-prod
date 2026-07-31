"""Per-number advisory locks — two savers of one number must serialize."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import asyncpg
import pytest

from db.migrate import run_migrations
from libs.core.constants import PHONE_GUARD_LOCK_NS
from libs.repositories.phone_guard import lock_phone_digits

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

_A = "998900000001"
_B = "998900000002"


async def test_two_transactions_on_one_number_serialize(
    test_pool: asyncpg.Pool,
) -> None:
    await run_migrations(test_pool)
    async with test_pool.acquire() as held, test_pool.acquire() as waiting:
        tx = held.transaction()
        await tx.start()
        await lock_phone_digits(held, [_A])

        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.5):
                async with waiting.transaction():
                    await lock_phone_digits(waiting, [_A])

        await tx.rollback()

        # Once the holder is done the waiter gets it immediately.
        async with asyncio.timeout(5), waiting.transaction():
            await lock_phone_digits(waiting, [_A])


async def test_different_numbers_never_block_each_other(
    test_pool: asyncpg.Pool,
) -> None:
    await run_migrations(test_pool)
    async with test_pool.acquire() as held, test_pool.acquire() as other:
        tx = held.transaction()
        await tx.start()
        await lock_phone_digits(held, [_A])

        async with asyncio.timeout(5), other.transaction():
            await lock_phone_digits(other, [_B])

        await tx.rollback()


async def test_keys_are_taken_in_sorted_order_once_each() -> None:
    # Sorted acquisition is what makes two savers with OVERLAPPING numbers
    # deadlock-free; the dedup keeps a repeated number from locking twice.
    conn = AsyncMock(spec=asyncpg.Connection)

    await lock_phone_digits(conn, ["998900000003", _A, _B, _A])

    keys = [call.args[2] for call in conn.execute.await_args_list]
    assert keys == [_A, _B, "998900000003"]
    assert all(
        call.args[1] == PHONE_GUARD_LOCK_NS for call in conn.execute.await_args_list
    )


async def test_empty_input_issues_no_statement() -> None:
    conn = AsyncMock(spec=asyncpg.Connection)

    await lock_phone_digits(conn, [])

    conn.execute.assert_not_awaited()
