"""Tests for WebhookResultStore — Redis hash for call results."""

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.services.webhook_result_store import CallResult, WebhookResultStore


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def store(redis: FakeRedis) -> WebhookResultStore:
    return WebhookResultStore(redis)


class TestStoreResult:
    @pytest.mark.asyncio
    async def test_stores_and_retrieves(self, store: WebhookResultStore) -> None:
        await store.store_result(
            telegram_id=111,
            contact_id=42,
            call_state="reached",
            seconds_talk=9,
        )
        results = await store.get_results(telegram_id=111)
        assert 42 in results
        assert results[42] == CallResult(call_state="reached", seconds_talk=9)

    @pytest.mark.asyncio
    async def test_multiple_contacts(self, store: WebhookResultStore) -> None:
        await store.store_result(111, 42, "reached", 9)
        await store.store_result(111, 43, "not_reached", 0)
        results = await store.get_results(111)
        assert len(results) == 2
        assert results[42].call_state == "reached"
        assert results[43].call_state == "not_reached"

    @pytest.mark.asyncio
    async def test_empty_when_no_results(self, store: WebhookResultStore) -> None:
        results = await store.get_results(telegram_id=999)
        assert results == {}

    @pytest.mark.asyncio
    async def test_different_managers_isolated(
        self, store: WebhookResultStore
    ) -> None:
        await store.store_result(111, 42, "reached", 9)
        await store.store_result(222, 42, "not_reached", 0)
        r1 = await store.get_results(111)
        r2 = await store.get_results(222)
        assert r1[42].call_state == "reached"
        assert r2[42].call_state == "not_reached"


class TestConsumeResults:
    @pytest.mark.asyncio
    async def test_returns_and_deletes_all(
        self, store: WebhookResultStore
    ) -> None:
        await store.store_result(111, 42, "reached", 9)
        await store.store_result(111, 43, "not_reached", 0)
        results = await store.consume_results(111)
        assert len(results) == 2
        # Verify deleted
        remaining = await store.get_results(111)
        assert remaining == {}

    @pytest.mark.asyncio
    async def test_empty_returns_empty(self, store: WebhookResultStore) -> None:
        results = await store.consume_results(999)
        assert results == {}
