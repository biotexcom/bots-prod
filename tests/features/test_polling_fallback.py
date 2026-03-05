"""Tests for _await_call_result polling task."""

from unittest.mock import AsyncMock

import pytest

from call_bot.features.trainee.dialog.windows.contact_card import _await_call_result
from call_bot.services.unitalk_service import CallHistoryResult
from call_bot.services.webhook_result_store import CallResult


class TestAwaitCallResult:
    @pytest.mark.asyncio
    async def test_stops_when_redis_has_result(self) -> None:
        """Webhook arrived -> Redis has result -> polling stops, triggers bg.update."""
        peeker = AsyncMock()
        peeker.peek_results.return_value = {
            42: CallResult(unitalk_state="ANSWER", seconds_talk=10),
        }
        history_checker = AsyncMock()
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        history_checker.check_call_history.assert_not_called()
        bg.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_falls_back_to_pull_api_when_redis_empty(self) -> None:
        """No webhook -> Redis empty -> pull API found -> store + bg.update."""
        peeker = AsyncMock()
        peeker.peek_results.return_value = {}
        writer = AsyncMock()
        history_checker = AsyncMock()
        history_checker.check_call_history.return_value = CallHistoryResult(
            unitalk_state="BUSY",
            seconds_talk=0,
        )
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            result_writer=writer,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        writer.store_result.assert_awaited_once_with(
            telegram_id=111,
            contact_id=42,
            unitalk_state="BUSY",
            seconds_talk=0,
        )
        bg.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_continues_polling_when_call_still_active(self) -> None:
        """No webhook, pull API returns None -> polls again until result found."""
        call_count = 0

        async def _peek(tid: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return {42: CallResult(unitalk_state="ANSWER", seconds_talk=20)}
            return {}

        peeker = AsyncMock()
        peeker.peek_results.side_effect = _peek
        history_checker = AsyncMock()
        history_checker.check_call_history.return_value = None
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        assert history_checker.check_call_history.call_count == 2
        bg.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_suppresses_errors_gracefully(self) -> None:
        """Redis error during poll -> continues polling, doesn't crash."""
        call_count = 0

        async def _peek(tid: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ConnectionError("Redis down")
            return {42: CallResult(unitalk_state="NO_ANSWER", seconds_talk=0)}

        peeker = AsyncMock()
        peeker.peek_results.side_effect = _peek
        history_checker = AsyncMock()
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        assert call_count == 2
        bg.update.assert_awaited_once_with({})
