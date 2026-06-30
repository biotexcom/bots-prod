"""§11.5: add_msg_id stamps last_activity; getters read/clear it."""

from __future__ import annotations

import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.qa.repositories.redis_qa_session import RedisQASession


@pytest.fixture
def qa_session() -> RedisQASession:
    return RedisQASession(FakeRedis(server=FakeServer(), decode_responses=True))


@pytest.mark.asyncio
async def test_add_msg_id_stamps_last_activity(qa_session: RedisQASession) -> None:
    await qa_session.add_msg_id(7, 100)
    assert await qa_session.get_last_activity(7) is not None


@pytest.mark.asyncio
async def test_clear_activity(qa_session: RedisQASession) -> None:
    await qa_session.add_msg_id(7, 100)
    await qa_session.clear_activity(7)
    assert await qa_session.get_last_activity(7) is None
