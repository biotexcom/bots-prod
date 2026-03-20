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
    @pytest.mark.asyncio
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        batch = [1, 2, 3]
        await session.save_batch(TELEGRAM_ID, batch, last_contact_id=3)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == batch

    @pytest.mark.asyncio
    async def test_get_returns_none_when_empty(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_batch(TELEGRAM_ID)
        assert result is None

    @pytest.mark.asyncio
    async def test_overwrites_previous(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_batch(TELEGRAM_ID, [99], last_contact_id=99)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == [99]

    @pytest.mark.asyncio
    async def test_different_users_isolated(self, session: RedisTraineeSession) -> None:
        await session.save_batch(111, [1], last_contact_id=1)
        await session.save_batch(222, [2], last_contact_id=2)
        assert await session.get_batch(111) == [1]
        assert await session.get_batch(222) == [2]


class TestLastContactId:
    @pytest.mark.asyncio
    async def test_saved_with_batch(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [42], last_contact_id=42)
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result == 42

    @pytest.mark.asyncio
    async def test_returns_none_when_empty(self, session: RedisTraineeSession) -> None:
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result is None


class TestMsgId:
    @pytest.mark.asyncio
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        await session.save_msg_id(TELEGRAM_ID, 12345)
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result == 12345

    @pytest.mark.asyncio
    async def test_returns_none_when_empty(self, session: RedisTraineeSession) -> None:
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result is None

    @pytest.mark.asyncio
    async def test_overwrites_previous(self, session: RedisTraineeSession) -> None:
        await session.save_msg_id(TELEGRAM_ID, 100)
        await session.save_msg_id(TELEGRAM_ID, 200)
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result == 200


class TestReset:
    @pytest.mark.asyncio
    async def test_clears_all_fields(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_msg_id(TELEGRAM_ID, 999)
        await session.reset(TELEGRAM_ID)
        assert await session.get_batch(TELEGRAM_ID) is None
        assert await session.get_last_contact_id(TELEGRAM_ID) is None
        assert await session.get_msg_id(TELEGRAM_ID) is None

    @pytest.mark.asyncio
    async def test_reset_nonexistent_is_noop(
        self, session: RedisTraineeSession
    ) -> None:
        await session.reset(999)  # should not raise


class TestTtl:
    @pytest.mark.asyncio
    async def test_save_batch_sets_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        ttl = await redis.ttl(f"trainee:session:{TELEGRAM_ID}")
        assert ttl > 0

    @pytest.mark.asyncio
    async def test_save_msg_id_sets_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_msg_id(TELEGRAM_ID, 123)
        ttl = await redis.ttl(f"trainee:session:{TELEGRAM_ID}")
        assert ttl > 0
