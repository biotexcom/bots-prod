"""Unit tests for RedisAdSession (fakeredis)."""

from __future__ import annotations

import pytest_asyncio
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.ad_telegram.repositories.redis_ad_session import RedisAdSession


@pytest_asyncio.fixture
async def session() -> RedisAdSession:
    redis = FakeRedis(server=FakeServer(), decode_responses=True)
    return RedisAdSession(redis)


async def test_anchor_roundtrip(session: RedisAdSession) -> None:
    assert await session.get_anchor(11) is None
    await session.save_anchor(11, 4242)
    assert await session.get_anchor(11) == 4242


async def test_greeting_roundtrip(session: RedisAdSession) -> None:
    await session.save_greeting(11, 99)
    assert await session.get_greeting(11) == 99


async def test_clear_flow_drops_anchor_keeps_submitted(session: RedisAdSession) -> None:
    await session.save_anchor(11, 4242)
    await session.set_submitted(11)
    await session.clear_flow(11)
    assert await session.get_anchor(11) is None
    assert await session.is_submitted(11) is True


async def test_submitted_flag(session: RedisAdSession) -> None:
    assert await session.is_submitted(11) is False
    await session.set_submitted(11)
    assert await session.is_submitted(11) is True
