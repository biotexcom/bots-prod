"""Tests for RedisTraineeSession — Redis hash for trainee batch + UI state."""

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


TELEGRAM_ID = 111222333


class TestSaveBatch:
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        batch = [1, 2, 3]
        await session.save_batch(TELEGRAM_ID, batch, last_contact_id=3)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == batch

    async def test_get_returns_none_when_empty(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_batch(TELEGRAM_ID)
        assert result is None

    async def test_overwrites_previous(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_batch(TELEGRAM_ID, [99], last_contact_id=99)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == [99]

    async def test_different_users_isolated(self, session: RedisTraineeSession) -> None:
        await session.save_batch(111, [1], last_contact_id=1)
        await session.save_batch(222, [2], last_contact_id=2)
        assert await session.get_batch(111) == [1]
        assert await session.get_batch(222) == [2]


class TestLastContactId:
    async def test_saved_with_batch(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [42], last_contact_id=42)
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result == 42

    async def test_returns_none_when_empty(self, session: RedisTraineeSession) -> None:
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result is None


class TestMsgId:
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        await session.save_msg_id(TELEGRAM_ID, 12345)
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result == 12345

    async def test_returns_none_when_empty(self, session: RedisTraineeSession) -> None:
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result is None

    async def test_overwrites_previous(self, session: RedisTraineeSession) -> None:
        await session.save_msg_id(TELEGRAM_ID, 100)
        await session.save_msg_id(TELEGRAM_ID, 200)
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result == 200


class TestReset:
    async def test_clears_all_fields(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_msg_id(TELEGRAM_ID, 999)
        await session.reset(TELEGRAM_ID)
        assert await session.get_batch(TELEGRAM_ID) is None
        assert await session.get_last_contact_id(TELEGRAM_ID) is None
        assert await session.get_msg_id(TELEGRAM_ID) is None

    async def test_reset_nonexistent_is_noop(
        self, session: RedisTraineeSession
    ) -> None:
        await session.reset(999)  # should not raise


class TestMsgIds:
    async def test_track_and_get(self, session: RedisTraineeSession) -> None:
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.track_msg_id(TELEGRAM_ID, 200)
        result = await session.get_msg_ids(TELEGRAM_ID)
        assert result == [100, 200]

    async def test_get_returns_empty_when_no_tracking(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_msg_ids(TELEGRAM_ID)
        assert result == []

    async def test_clear_removes_all(self, session: RedisTraineeSession) -> None:
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.track_msg_id(TELEGRAM_ID, 200)
        await session.clear_msg_ids(TELEGRAM_ID)
        result = await session.get_msg_ids(TELEGRAM_ID)
        assert result == []

    async def test_different_users_isolated(
        self, session: RedisTraineeSession
    ) -> None:
        await session.track_msg_id(111, 10)
        await session.track_msg_id(222, 20)
        assert await session.get_msg_ids(111) == [10]
        assert await session.get_msg_ids(222) == [20]

    async def test_reset_clears_msg_ids(self, session: RedisTraineeSession) -> None:
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.reset(TELEGRAM_ID)
        assert await session.get_msg_ids(TELEGRAM_ID) == []

    async def test_reset_keep_cursor_preserves_msg_ids(
        self, session: RedisTraineeSession
    ) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.reset_keep_cursor(TELEGRAM_ID)
        assert await session.get_msg_ids(TELEGRAM_ID) == [100]


class TestTtl:
    async def test_save_batch_no_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        ttl = await redis.ttl(f"call:session:{TELEGRAM_ID}")
        assert ttl == -1  # -1 = no expiry

    async def test_save_msg_id_no_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_msg_id(TELEGRAM_ID, 123)
        ttl = await redis.ttl(f"call:session:{TELEGRAM_ID}")
        assert ttl == -1


class TestCallTopicThreadId:
    async def test_round_trip(self, session: RedisTraineeSession) -> None:
        await session.save_call_topic_thread_id(TELEGRAM_ID, 999)
        assert await session.get_call_topic_thread_id(TELEGRAM_ID) == 999

    async def test_missing_returns_none(
        self, session: RedisTraineeSession,
    ) -> None:
        assert await session.get_call_topic_thread_id(TELEGRAM_ID) is None

    async def test_survives_reset_keep_cursor(
        self, session: RedisTraineeSession,
    ) -> None:
        """Thread ID should not be wiped by mid-flow /start reset."""
        await session.save_call_topic_thread_id(TELEGRAM_ID, 999)
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.reset_keep_cursor(TELEGRAM_ID)
        assert await session.get_call_topic_thread_id(TELEGRAM_ID) == 999
