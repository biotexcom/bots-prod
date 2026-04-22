"""Tests for RedisPotentialSession using fakeredis."""

from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from potential.repositories.redis_potential_session import RedisPotentialSession

# pytest-asyncio `auto` mode (pyproject.toml) — no `pytestmark = pytest.mark.asyncio` needed.


@pytest.fixture
async def session() -> RedisPotentialSession:
    redis = FakeRedis(decode_responses=True)
    return RedisPotentialSession(redis)


async def test_thread_id_round_trip(session: RedisPotentialSession) -> None:
    await session.save_thread_id(42, 1001)
    assert await session.get_thread_id(42) == 1001


async def test_missing_thread_id_returns_none(session: RedisPotentialSession) -> None:
    assert await session.get_thread_id(99) is None


async def test_clear_thread_id(session: RedisPotentialSession) -> None:
    await session.save_thread_id(42, 1001)
    await session.save_msg_id(42, 500)
    await session.clear_thread_id(42)
    assert await session.get_thread_id(42) is None
    assert await session.get_msg_id(42) is None


async def test_msg_id_round_trip(session: RedisPotentialSession) -> None:
    await session.save_msg_id(42, 555)
    assert await session.get_msg_id(42) == 555


async def test_clear_msg_id_only(session: RedisPotentialSession) -> None:
    await session.save_thread_id(42, 1001)
    await session.save_msg_id(42, 555)
    await session.clear_msg_id(42)
    assert await session.get_msg_id(42) is None
    assert await session.get_thread_id(42) == 1001


async def test_page_filter_opened_contact_id(session: RedisPotentialSession) -> None:
    await session.save_ui_state(
        42,
        page=3,
        filter_key="waiting_period",
        opened_contact_id=None,
    )
    state = await session.get_ui_state(42)
    assert state == {"page": 3, "filter": "waiting_period", "opened_contact_id": None}


async def test_ui_state_with_opened_contact_id(
    session: RedisPotentialSession,
) -> None:
    await session.save_ui_state(
        42,
        page=0,
        filter_key=None,
        opened_contact_id=12345,
    )
    state = await session.get_ui_state(42)
    assert state == {"page": 0, "filter": None, "opened_contact_id": 12345}


async def test_ttl_is_30_days(session: RedisPotentialSession) -> None:
    await session.save_thread_id(42, 1001)
    redis = session._redis
    ttl = await redis.ttl("pot:session:42")
    assert 29 * 86400 < ttl <= 30 * 86400


async def test_unlink_removes_key(session: RedisPotentialSession) -> None:
    await session.save_thread_id(42, 1001)
    await session.unlink(42)
    assert await session.get_thread_id(42) is None


# Property-based round-trip — catches TypedDict field drift (PM-6).
@given(
    page=st.integers(min_value=0, max_value=10_000),
    filter_key=st.one_of(
        st.none(),
        st.sampled_from(["today", "overdue", "waiting_period"]),
    ),
    opened_contact_id=st.one_of(
        st.none(),
        st.integers(min_value=1, max_value=10**12),
    ),
)
@settings(
    max_examples=50,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
async def test_ui_state_round_trip(
    session: RedisPotentialSession,
    page: int,
    filter_key: str | None,
    opened_contact_id: int | None,
) -> None:
    await session.save_ui_state(
        42,
        page=page,
        filter_key=filter_key,
        opened_contact_id=opened_contact_id,
    )
    state = await session.get_ui_state(42)
    assert state["page"] == page
    assert state["filter"] == filter_key
    assert state["opened_contact_id"] == opened_contact_id
