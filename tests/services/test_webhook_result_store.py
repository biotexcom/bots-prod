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


class TestCallResult:
    def test_has_unitalk_state_field(self) -> None:
        r = CallResult(unitalk_state="ANSWER", seconds_talk=15)
        assert r.unitalk_state == "ANSWER"
        assert r.seconds_talk == 15

    def test_no_call_state_field(self) -> None:
        """call_state removed — only unitalk_state."""
        r = CallResult(unitalk_state="BUSY", seconds_talk=0)
        assert not hasattr(r, "call_state")


class TestStoreResult:
    @pytest.mark.asyncio
    async def test_stores_and_retrieves(self, store: WebhookResultStore) -> None:
        await store.store_result(
            telegram_id=111,
            contact_id=42,
            unitalk_state="ANSWER",
            seconds_talk=9,
        )
        results = await store.consume_results(telegram_id=111)
        assert 42 in results
        assert results[42] == CallResult(unitalk_state="ANSWER", seconds_talk=9)

    @pytest.mark.asyncio
    async def test_multiple_contacts(self, store: WebhookResultStore) -> None:
        await store.store_result(111, 42, "ANSWER", 9)
        await store.store_result(111, 43, "NO_ANSWER", 0)
        results = await store.consume_results(111)
        assert len(results) == 2
        assert results[42].unitalk_state == "ANSWER"
        assert results[43].unitalk_state == "NO_ANSWER"

    @pytest.mark.asyncio
    async def test_empty_when_no_results(self, store: WebhookResultStore) -> None:
        results = await store.consume_results(telegram_id=999)
        assert results == {}

    @pytest.mark.asyncio
    async def test_different_managers_isolated(
        self, store: WebhookResultStore
    ) -> None:
        await store.store_result(111, 42, "ANSWER", 9)
        await store.store_result(222, 42, "NO_ANSWER", 0)
        r1 = await store.consume_results(111)
        r2 = await store.consume_results(222)
        assert r1[42].unitalk_state == "ANSWER"
        assert r2[42].unitalk_state == "NO_ANSWER"


class TestPeekResults:
    @pytest.mark.asyncio
    async def test_peeks_without_deleting(self, store: WebhookResultStore) -> None:
        await store.store_result(111, 42, "ANSWER", 9)
        peeked = await store.peek_results(111)
        assert 42 in peeked
        assert peeked[42].unitalk_state == "ANSWER"
        # Still there after peek
        consumed = await store.consume_results(111)
        assert 42 in consumed

    @pytest.mark.asyncio
    async def test_empty_returns_empty(self, store: WebhookResultStore) -> None:
        results = await store.peek_results(999)
        assert results == {}


class TestConsumeResults:
    @pytest.mark.asyncio
    async def test_returns_and_deletes_all(self, store: WebhookResultStore) -> None:
        await store.store_result(111, 42, "ANSWER", 9)
        await store.store_result(111, 43, "NO_ANSWER", 0)
        results = await store.consume_results(111)
        assert len(results) == 2
        # Verify deleted
        remaining = await store.consume_results(111)
        assert remaining == {}

    @pytest.mark.asyncio
    async def test_empty_returns_empty(self, store: WebhookResultStore) -> None:
        results = await store.consume_results(999)
        assert results == {}
