"""Tests that @stamina.retry works on Redis store/consume."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.services.webhook_result_store import WebhookResultStore


@pytest.mark.usefixtures("_real_stamina")
class TestRedisRetry:
    @pytest.mark.asyncio
    async def test_store_result_retries_on_connection_error(self) -> None:
        """store_result retries on ConnectionError, succeeds on 2nd attempt."""
        redis_mock = AsyncMock()
        store = WebhookResultStore(redis_mock)
        pipe = AsyncMock()
        pipe.hset = AsyncMock()
        pipe.expire = AsyncMock()
        pipe.execute = AsyncMock(side_effect=[ConnectionError("down"), None])
        pipe.__aenter__ = AsyncMock(return_value=pipe)
        pipe.__aexit__ = AsyncMock(return_value=False)
        redis_mock.pipeline = MagicMock(return_value=pipe)

        await store.store_result(
            telegram_id=111, contact_id=1, unitalk_state="ANSWER", seconds_talk=10
        )
        assert pipe.execute.call_count == 2

    @pytest.mark.asyncio
    async def test_consume_results_retries_on_timeout(self) -> None:
        """consume_results retries on TimeoutError, succeeds on 2nd attempt."""
        redis_mock = AsyncMock()
        store = WebhookResultStore(redis_mock)
        redis_mock.hgetall = AsyncMock(
            side_effect=[TimeoutError("timeout"), {}]
        )
        result = await store.consume_results(telegram_id=111)
        assert result == {}
        assert redis_mock.hgetall.call_count == 2
