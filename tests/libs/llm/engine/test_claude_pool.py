import asyncio

import pytest

from libs.llm.engine.claude_pool import DEFAULT_CONCURRENCY, DEFAULT_POOL, ClaudePool


def test_default_pool_named_and_capped() -> None:
    assert DEFAULT_POOL.name == "default"
    assert DEFAULT_CONCURRENCY == 2
    assert DEFAULT_POOL._sem._value == 2


def test_pool_is_frozen() -> None:
    pool = ClaudePool("lab", asyncio.Semaphore(2))
    with pytest.raises(AttributeError):
        pool.name = "x"  # type: ignore[misc]


async def test_cap_one_pool_serializes_under_barrier() -> None:
    """Acceptance §1: same pool at cap serializes; the second waiter blocks
    until the first releases."""
    pool = ClaudePool("t", asyncio.Semaphore(1))
    order: list[str] = []
    first_holds = asyncio.Event()
    release_first = asyncio.Event()

    async def first() -> None:
        async with pool._sem:
            order.append("first-in")
            first_holds.set()
            await release_first.wait()
            order.append("first-out")

    async def second() -> None:
        await first_holds.wait()
        async with pool._sem:
            order.append("second-in")

    async with asyncio.TaskGroup() as tg:
        tg.create_task(first())
        t2 = tg.create_task(second())
        await first_holds.wait()
        await asyncio.sleep(0)
        assert "second-in" not in order  # blocked at the cap
        release_first.set()
        await t2

    assert order == ["first-in", "first-out", "second-in"]


async def test_two_pools_run_concurrently() -> None:
    """Acceptance §1: distinct pools do NOT block each other."""
    a = ClaudePool("a", asyncio.Semaphore(1))
    b = ClaudePool("b", asyncio.Semaphore(1))
    both_in = asyncio.Event()
    count = 0

    async def hold(pool: ClaudePool) -> None:
        nonlocal count
        async with pool._sem:
            count += 1
            if count == 2:
                both_in.set()
            await both_in.wait()

    async with asyncio.timeout(2):
        async with asyncio.TaskGroup() as tg:
            tg.create_task(hold(a))
            tg.create_task(hold(b))
    assert count == 2
