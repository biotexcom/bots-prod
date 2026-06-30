"""RedisObzvonLock cache-aside flag store (Task 4)."""

from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis

from apps.potential.repositories.redis_obzvon_lock import RedisObzvonLock


@pytest.fixture
def store() -> RedisObzvonLock:
    return RedisObzvonLock(FakeRedis(decode_responses=True))


async def test_missing_flag_reads_none(store: RedisObzvonLock) -> None:
    assert await store.get(123) is None  # cold cache → caller treats as unlocked


async def test_set_true_then_get_true(store: RedisObzvonLock) -> None:
    await store.set(123, True)
    assert await store.get(123) is True


async def test_set_false_then_get_false(store: RedisObzvonLock) -> None:
    await store.set(123, False)
    assert await store.get(123) is False
