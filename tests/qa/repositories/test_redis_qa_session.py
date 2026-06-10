from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis

from qa.repositories.redis_qa_session import RedisQASession

_TTL = 86400


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisQASession:
    return RedisQASession(redis)


async def test_add_and_get_msg_ids(session: RedisQASession) -> None:
    await session.add_msg_id(42, 100)
    await session.add_msg_id(42, 200)
    ids = await session.get_msg_ids(42)
    assert ids == [100, 200]


async def test_get_msg_ids_empty(session: RedisQASession) -> None:
    ids = await session.get_msg_ids(99)
    assert ids == []


async def test_clear(session: RedisQASession) -> None:
    await session.add_msg_id(42, 100)
    await session.add_msg_id(42, 200)
    await session.clear(42)
    ids = await session.get_msg_ids(42)
    assert ids == []


async def test_ttl_set_on_add(session: RedisQASession, redis: FakeRedis) -> None:
    await session.add_msg_id(42, 100)
    ttl = await redis.ttl("qa:42:msg_ids")
    assert 0 < ttl <= _TTL


async def test_separate_users(session: RedisQASession) -> None:
    await session.add_msg_id(1, 10)
    await session.add_msg_id(2, 20)
    assert await session.get_msg_ids(1) == [10]
    assert await session.get_msg_ids(2) == [20]


async def test_pairs_roundtrip_and_cap_trim(session: RedisQASession) -> None:
    for i in range(25):
        await session.add_pair(7, f"q{i}", f"a{i}")
    pairs = await session.get_pairs(7)
    assert len(pairs) <= 20  # soft cap on pair count
    assert pairs[-1] == ("q24", "a24")  # newest kept
    assert all(isinstance(p, tuple) for p in pairs)
    await session.clear(7)
    assert await session.get_pairs(7) == []


async def test_clear_removes_both_msg_ids_and_history(
    session: RedisQASession,
) -> None:
    await session.add_msg_id(7, 100)
    await session.add_pair(7, "q", "a")
    await session.clear(7)
    assert await session.get_msg_ids(7) == []
    assert await session.get_pairs(7) == []
