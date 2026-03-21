"""Tests for RedisCallState — Redis hash for per-contact call state."""

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.errors import CallError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from call_bot.repositories.redis_call_state import RedisCallState


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def store(redis: FakeRedis) -> RedisCallState:
    return RedisCallState(redis)


TID = 111222333  # telegram_id
CID = 42  # contact_id


class TestSetCalling:
    @pytest.mark.asyncio
    async def test_marks_as_calling(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.5)
        state = await store.get_state(TID, CID)
        assert state.started_at == 1000.5
        assert state.phone == "+79001234567"
        assert state.result is None

    @pytest.mark.asyncio
    async def test_sets_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        assert await store.has_active_call(TID) is True

    @pytest.mark.asyncio
    async def test_preserves_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.set_calling(TID, CID, phone="+79001234567", started_at=2000.0)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1

    @pytest.mark.asyncio
    async def test_phone_preserved_in_result(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        state = await store.get_state(TID, CID)
        assert state.phone == "+79001234567"


class TestSetResult:
    @pytest.mark.asyncio
    async def test_stores_result(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.ANSWER
        assert state.seconds_talk == 42

    @pytest.mark.asyncio
    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_preserves_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1

    @pytest.mark.asyncio
    async def test_result_without_prior_calling(self, store: RedisCallState) -> None:
        """Webhook can arrive before poller sets calling state."""
        await store.set_result(TID, CID, result="BUSY", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.BUSY

    @pytest.mark.asyncio
    async def test_has_result_true(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        assert await store.has_result(TID, CID) is True

    @pytest.mark.asyncio
    async def test_has_result_false(self, store: RedisCallState) -> None:
        assert await store.has_result(TID, CID) is False


class TestSetError:
    @pytest.mark.asyncio
    async def test_stores_error(self, store: RedisCallState) -> None:
        await store.set_error(TID, CID, CallError.SIP_NOT_FOUND)
        state = await store.get_state(TID, CID)
        assert state.before_call_error is CallError.SIP_NOT_FOUND
        assert state.result is None

    @pytest.mark.asyncio
    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_error(TID, CID, CallError.API_DOWN)
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_preserves_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.set_error(TID, CID, CallError.SIP_BUSY)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1


class TestGetState:
    @pytest.mark.asyncio
    async def test_default_when_empty(self, store: RedisCallState) -> None:
        state = await store.get_state(TID, CID)
        assert state == ContactState()

    @pytest.mark.asyncio
    async def test_different_contacts_isolated(self, store: RedisCallState) -> None:
        await store.set_result(TID, 1, result="ANSWER", seconds_talk=10)
        await store.set_result(TID, 2, result="BUSY", seconds_talk=0)
        s1 = await store.get_state(TID, 1)
        s2 = await store.get_state(TID, 2)
        assert s1.result is CallResult.ANSWER
        assert s2.result is CallResult.BUSY

    @pytest.mark.asyncio
    async def test_different_users_isolated(self, store: RedisCallState) -> None:
        await store.set_result(111, CID, result="ANSWER", seconds_talk=10)
        await store.set_result(222, CID, result="BUSY", seconds_talk=0)
        s1 = await store.get_state(111, CID)
        s2 = await store.get_state(222, CID)
        assert s1.result is CallResult.ANSWER
        assert s2.result is CallResult.BUSY


class TestClearCalling:
    @pytest.mark.asyncio
    async def test_clears_started_at(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.clear_calling(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.started_at is None

    @pytest.mark.asyncio
    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.clear_calling(TID, CID)
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_preserves_result(self, store: RedisCallState) -> None:
        """clear_calling should not wipe existing result."""
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        await store.clear_calling(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.ANSWER


class TestPrepareRetry:
    @pytest.mark.asyncio
    async def test_increments_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1

    @pytest.mark.asyncio
    async def test_clears_result_and_error(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0)
        await store.prepare_retry(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.result is None
        assert state.before_call_error is None
        assert state.seconds_talk == 0
        assert state.started_at is None

    @pytest.mark.asyncio
    async def test_double_retry(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.prepare_retry(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 2


class TestHasActiveCall:
    @pytest.mark.asyncio
    async def test_false_when_empty(self, store: RedisCallState) -> None:
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_true_during_call(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        assert await store.has_active_call(TID) is True


class TestReset:
    @pytest.mark.asyncio
    async def test_clears_all(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, 99, result="ANSWER", seconds_talk=10)
        await store.reset(TID)
        assert await store.get_state(TID, CID) == ContactState()
        assert await store.get_state(TID, 99) == ContactState()
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_reset_nonexistent_is_noop(self, store: RedisCallState) -> None:
        await store.reset(999)  # should not raise


class TestTtl:
    @pytest.mark.asyncio
    async def test_set_calling_sets_ttl(
        self, store: RedisCallState, redis: FakeRedis
    ) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        ttl_call = await redis.ttl(f"trainee:call:{TID}")
        ttl_flag = await redis.ttl(f"trainee:calling:{TID}")
        assert ttl_call > 0
        assert ttl_flag > 0

    @pytest.mark.asyncio
    async def test_calling_flag_ttl_shorter_than_call_hash(
        self, store: RedisCallState, redis: FakeRedis
    ) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        ttl_call = await redis.ttl(f"trainee:call:{TID}")
        ttl_flag = await redis.ttl(f"trainee:calling:{TID}")
        assert ttl_flag < ttl_call


class TestLangPreservation:
    @pytest.mark.asyncio
    async def test_set_calling_stores_lang(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0, lang="uz")
        state = await store.get_state(TID, CID)
        assert state.lang == "uz"

    @pytest.mark.asyncio
    async def test_set_calling_defaults_to_ru(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        state = await store.get_state(TID, CID)
        assert state.lang == "ru"

    @pytest.mark.asyncio
    async def test_set_result_preserves_lang(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0, lang="uz")
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        state = await store.get_state(TID, CID)
        assert state.lang == "uz"

    @pytest.mark.asyncio
    async def test_set_error_preserves_lang(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0, lang="uz")
        await store.set_error(TID, CID, error=CallError.SIP_NOT_FOUND)
        state = await store.get_state(TID, CID)
        assert state.lang == "uz"

    @pytest.mark.asyncio
    async def test_prepare_retry_preserves_lang(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0, lang="uz")
        await store.prepare_retry(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.lang == "uz"

    @pytest.mark.asyncio
    async def test_get_state_default_lang(self, store: RedisCallState) -> None:
        state = await store.get_state(TID, CID)
        assert state.lang == "ru"

    @pytest.mark.asyncio
    async def test_get_batch_states_reads_lang(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0, lang="uz")
        states = await store.get_batch_states(TID, [CID])
        assert states[CID].lang == "uz"
