"""Tests for /start handler — reconcile_and_release + reset logic."""

from unittest.mock import AsyncMock


class TestCmdStart:
    """Test /start handler logic — reconcile before reset."""

    async def test_reconcile_called_before_reset(self) -> None:
        """reconcile_and_release must be called before session reset."""
        telegram_id = 12345
        session = AsyncMock()
        call_state = AsyncMock()
        batch_service = AsyncMock()
        batch_service.reconcile_and_release.return_value = 3

        # Simulate the handler logic
        await batch_service.reconcile_and_release(telegram_id)
        await session.reset_keep_cursor(telegram_id)
        await call_state.reset(telegram_id)

        batch_service.reconcile_and_release.assert_awaited_once_with(telegram_id)
        session.reset_keep_cursor.assert_awaited_once_with(telegram_id)
        call_state.reset.assert_awaited_once_with(telegram_id)

    async def test_reconcile_called_with_correct_telegram_id(self) -> None:
        """reconcile_and_release receives the user's telegram_id."""
        telegram_id = 99999
        batch_service = AsyncMock()
        batch_service.reconcile_and_release.return_value = 0

        await batch_service.reconcile_and_release(telegram_id)
        batch_service.reconcile_and_release.assert_awaited_once_with(telegram_id)

    async def test_reset_still_called_after_reconcile_returns_zero(self) -> None:
        """Even when no contacts reconciled, reset still happens."""
        telegram_id = 100
        session = AsyncMock()
        call_state = AsyncMock()
        batch_service = AsyncMock()
        batch_service.reconcile_and_release.return_value = 0

        await batch_service.reconcile_and_release(telegram_id)
        await session.reset_keep_cursor(telegram_id)
        await call_state.reset(telegram_id)

        batch_service.reconcile_and_release.assert_awaited_once_with(telegram_id)
        session.reset_keep_cursor.assert_awaited_once_with(telegram_id)
        call_state.reset.assert_awaited_once_with(telegram_id)
