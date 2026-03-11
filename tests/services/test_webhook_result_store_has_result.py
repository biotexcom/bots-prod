"""Tests for WebhookResultStore.has_result() method."""

import pytest

from call_bot.services.webhook_result_store import WebhookResultStore


@pytest.mark.asyncio
class TestHasResult:
    """Test has_result — non-destructive HEXISTS check (FakeRedis)."""

    async def test_returns_false_when_no_result(
        self,
        webhook_store: WebhookResultStore,
    ) -> None:
        assert await webhook_store.has_result(telegram_id=100, contact_id=1) is False

    async def test_returns_true_after_store(
        self,
        webhook_store: WebhookResultStore,
    ) -> None:
        await webhook_store.store_result(
            telegram_id=100,
            contact_id=1,
            unitalk_state="ANSWER",
            seconds_talk=20,
        )
        assert await webhook_store.has_result(telegram_id=100, contact_id=1) is True

    async def test_does_not_consume_result(
        self,
        webhook_store: WebhookResultStore,
    ) -> None:
        """has_result is non-destructive — result still available after check."""
        await webhook_store.store_result(
            telegram_id=100,
            contact_id=1,
            unitalk_state="ANSWER",
            seconds_talk=20,
        )
        await webhook_store.has_result(telegram_id=100, contact_id=1)
        results = await webhook_store.consume_results(telegram_id=100)
        assert 1 in results

    async def test_different_contact_id_returns_false(
        self,
        webhook_store: WebhookResultStore,
    ) -> None:
        await webhook_store.store_result(
            telegram_id=100,
            contact_id=1,
            unitalk_state="ANSWER",
            seconds_talk=20,
        )
        assert await webhook_store.has_result(telegram_id=100, contact_id=999) is False
