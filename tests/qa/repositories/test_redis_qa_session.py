from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis
from hypothesis import given
from hypothesis import strategies as st

from qa.repositories.redis_qa_session import RedisQASession, _trim_pairs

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


class TestTrimPairs:
    """_trim_pairs: drop oldest WHOLE pairs until under both soft caps."""

    def test_char_cap_drops_oldest(self) -> None:
        big = "х" * 4000
        pairs = [[big, big], ["q", "a"]]
        assert _trim_pairs(pairs) == [["q", "a"]]  # 8000 chars > 6000 → oldest out

    def test_single_huge_pair_never_dropped(self) -> None:
        # «never below one pair»: one over-cap pair survives whole.
        huge = [["х" * 5000, "х" * 5000]]
        assert _trim_pairs(huge) == huge

    def test_under_caps_unchanged(self) -> None:
        pairs = [[f"q{i}", f"a{i}"] for i in range(5)]
        assert _trim_pairs(pairs) == pairs

    @given(
        st.lists(
            st.lists(st.text(max_size=1500), min_size=2, max_size=2),
            max_size=30,
        )
    )
    def test_property_suffix_and_caps(self, pairs: list[list[str]]) -> None:
        trimmed = _trim_pairs(pairs)
        # Result is a SUFFIX of the input (only oldest dropped, order kept).
        assert trimmed == pairs[len(pairs) - len(trimmed) :]
        if pairs:
            assert trimmed  # never empties a non-empty history
            assert trimmed[-1] == pairs[-1]  # newest always kept
        if len(trimmed) > 1:  # caps hold unless the single-pair floor applies
            assert len(trimmed) <= 20
            assert sum(len(q) + len(a) for q, a in trimmed) <= 6000


async def test_history_ttl_is_seven_days(
    session: RedisQASession, redis: FakeRedis
) -> None:
    # History outlives the 24h msg_ids TTL deliberately — it matches the 7-day
    # FSM RedisStorage safety net. A swap of the two constants must fail here.
    await session.add_pair(7, "q", "a")
    ttl = await redis.ttl("qa:7:history")
    assert 86400 < ttl <= 604800
