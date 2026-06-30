"""Tests for CallService — call initiation + history refresh."""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, patch

import pytest
from fakeredis.aioredis import FakeRedis

from apps.call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallError
from apps.call_bot.models.refresh_result import RefreshResult
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.call_service import CallService


class _Deps:
    def __init__(self) -> None:
        self.call_initiator = AsyncMock()
        self.call_history = AsyncMock()
        self.call_state = AsyncMock()
        self.call_marker = AsyncMock()
        self.disposition_writer = AsyncMock()
        self.manager_reader = AsyncMock()


@pytest.fixture
def mock_deps() -> _Deps:
    """Create all mock dependencies for CallService."""
    deps = _Deps()
    manager = AsyncMock()
    manager.sip_line = "10884"
    deps.manager_reader.get_by_telegram_id.return_value = manager
    return deps


@pytest.fixture
def service(mock_deps: _Deps) -> CallService:
    return CallService(
        call_initiator=mock_deps.call_initiator,
        call_history=mock_deps.call_history,
        call_state=mock_deps.call_state,
        call_marker=mock_deps.call_marker,
        disposition_writer=mock_deps.disposition_writer,
        manager_reader=mock_deps.manager_reader,
    )


class TestCallServiceCall:
    async def test_successful_call(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        result = await service.call(
            telegram_id=123,
            contact_id=456,
            phone="+998901234567",
        )
        assert result.started_at is not None
        assert result.phone == "+998901234567"
        assert result.before_call_error is None
        mock_deps.call_state.set_calling.assert_awaited_once()

    async def test_uses_manager_sip_line(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        await service.call(telegram_id=123, contact_id=456, phone="+998901234567")
        mock_deps.call_initiator.direct_call.assert_awaited_once()
        call_kwargs = mock_deps.call_initiator.direct_call.call_args.kwargs
        assert call_kwargs["sip"] == "10884"

    async def test_no_sip_line_returns_error(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        manager = AsyncMock()
        manager.sip_line = None
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager
        result = await service.call(
            telegram_id=123,
            contact_id=456,
            phone="+998901234567",
        )
        assert result.before_call_error == CallError.SIP_NOT_FOUND
        mock_deps.call_state.set_error.assert_awaited_once()

    async def test_no_manager_returns_sip_error(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        mock_deps.manager_reader.get_by_telegram_id.return_value = None
        result = await service.call(
            telegram_id=123,
            contact_id=456,
            phone="+998901234567",
        )
        assert result.before_call_error == CallError.SIP_NOT_FOUND
        mock_deps.call_state.set_error.assert_awaited_once()

    async def test_sip_not_found_error(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        mock_deps.call_initiator.direct_call.side_effect = SipNotFoundError(sip="10884")
        result = await service.call(
            telegram_id=123, contact_id=456, phone="+998901234567"
        )
        assert result.before_call_error == CallError.SIP_NOT_FOUND
        mock_deps.call_state.set_error.assert_awaited_once()

    async def test_sip_not_ready_error(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        mock_deps.call_initiator.direct_call.side_effect = SipNotReadyError(sip="10884")
        result = await service.call(
            telegram_id=123, contact_id=456, phone="+998901234567"
        )
        assert result.before_call_error == CallError.SIP_BUSY
        # No call ever connected -> contact must NOT be marked called.
        mock_deps.call_marker.mark_called.assert_not_called()

    async def test_wrong_phone_trashes_with_wrong_number_and_mirrors_disposition(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        mock_deps.call_initiator.direct_call.side_effect = WrongPhoneError(phone="+1")
        result = await service.call(telegram_id=123, contact_id=456, phone="+1")
        assert result.before_call_error == CallError.WRONG_PHONE
        mock_deps.disposition_writer.move_to_trash.assert_awaited_once_with(
            456,
            trash_reason="wrong_number",
            trashed_by=0,
        )
        # INVARIANT: итог mirrored to Redis synchronously, before any render.
        mock_deps.call_state.set_disposition.assert_awaited_once_with(
            123, 456, "wrong_number"
        )

    async def test_wrong_phone_final_redis_state_has_disposition_and_error(
        self, mock_deps: _Deps
    ) -> None:
        """Integration: a real RedisCallState proves the wrong-phone итог mirror
        SURVIVES set_error's carry-forward end-to-end.

        The mock-based test above only asserts both writes were *called*; this one
        asserts the final persisted blob carries BOTH disposition="wrong_number"
        AND before_call_error=WRONG_PHONE. It fails if set_error ever stops
        carrying the disposition forward (the order is harmless, the carry-forward
        is load-bearing — render reads the final blob, not the call sequence).
        """
        real_call_state = RedisCallState(FakeRedis(decode_responses=True))
        service = CallService(
            call_initiator=mock_deps.call_initiator,
            call_history=mock_deps.call_history,
            call_state=real_call_state,
            call_marker=mock_deps.call_marker,
            disposition_writer=mock_deps.disposition_writer,
            manager_reader=mock_deps.manager_reader,
        )
        mock_deps.call_initiator.direct_call.side_effect = WrongPhoneError(phone="+1")

        await service.call(telegram_id=123, contact_id=456, phone="+1")

        stored = await real_call_state.get_state(123, 456)
        assert stored.disposition == "wrong_number"
        assert stored.before_call_error == CallError.WRONG_PHONE

    async def test_unitalk_error(self, service: CallService, mock_deps: _Deps) -> None:
        mock_deps.call_initiator.direct_call.side_effect = UnitalkError("down")
        result = await service.call(
            telegram_id=123, contact_id=456, phone="+998901234567"
        )
        assert result.before_call_error == CallError.API_DOWN

    async def test_meta_format(self, service: CallService, mock_deps: _Deps) -> None:
        await service.call(telegram_id=123, contact_id=456, phone="+998901234567")
        call_kwargs = mock_deps.call_initiator.direct_call.call_args.kwargs
        assert call_kwargs["meta"] == "456:123"

    async def test_sets_lang_from_contextvar(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        with patch("apps.call_bot.services.call_service._lang_var") as mock_lang:
            mock_lang.get.return_value = "uz"
            await service.call(telegram_id=123, contact_id=456, phone="+998901234567")
        call_kwargs = mock_deps.call_state.set_calling.call_args.kwargs
        assert call_kwargs["lang"] == "uz"


class TestCallServiceRefresh:
    async def test_not_calling_returns_empty(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        mock_deps.call_state.get_state.return_value = ContactState()
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result == RefreshResult()

    async def test_already_has_result_rerenders(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        """Webhook stored result but its render failed: the card is stale.
        refresh() must signal a re-render (state_changed=True) WITHOUT calling
        the History API."""
        from apps.call_bot.models.enums import CallResult

        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=1.0,
            result=CallResult.ANSWER,
        )
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result == RefreshResult(state_changed=True)
        # Re-render only: the result is already persisted — no History API call
        # and no re-write of the result / mark_called.
        mock_deps.call_history.get_call_history.assert_not_awaited()
        mock_deps.call_state.set_result.assert_not_awaited()
        mock_deps.call_marker.mark_called.assert_not_awaited()

    async def test_too_early(self, service: CallService, mock_deps: _Deps) -> None:
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 3,
            phone="+998901234567",
        )
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result.too_early is True

    async def test_refresh_allows_after_5_seconds(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        """Refresh should work after 5 seconds, not 15."""
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 6,
            phone="+998901234567",
        )
        mock_deps.call_history.get_call_history.return_value = []
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result.too_early is False

    async def test_no_phone(self, service: CallService, mock_deps: _Deps) -> None:
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60,
        )
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result == RefreshResult()

    async def test_api_error(self, service: CallService, mock_deps: _Deps) -> None:
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60,
            phone="+998901234567",
        )
        mock_deps.call_history.get_call_history.side_effect = UnitalkError("down")
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result.api_error is True

    async def test_result_found(self, service: CallService, mock_deps: _Deps) -> None:
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60,
            phone="+998901234567",
        )
        entry = AsyncMock()
        entry.state = "ANSWER"
        entry.seconds_full_time = 30
        entry.seconds_talk = 15
        entry.cause = 16
        entry.to = ["998901234567"]
        mock_deps.call_history.get_call_history.return_value = [entry]
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result.state_changed is True
        mock_deps.call_state.set_result.assert_awaited_once()
        mock_deps.call_marker.mark_called.assert_awaited_once_with(
            456, "ANSWER", cause=16
        )

    async def test_nomoney_skips_mark_called(
        self, service: CallService, mock_deps: _Deps
    ) -> None:
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60,
            phone="+998901234567",
        )
        entry = AsyncMock()
        entry.state = "NOMONEY"
        entry.seconds_full_time = 5
        entry.seconds_talk = 0
        entry.cause = 16
        entry.to = ["998901234567"]
        mock_deps.call_history.get_call_history.return_value = [entry]
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result.state_changed is True
        mock_deps.call_marker.mark_called.assert_not_awaited()

    async def test_still_calling(self, service: CallService, mock_deps: _Deps) -> None:
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60,
            phone="+998901234567",
        )
        entry = AsyncMock()
        entry.state = None
        entry.seconds_full_time = 0
        entry.to = ["998901234567"]
        mock_deps.call_history.get_call_history.return_value = [entry]
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result.still_calling is True

    async def test_call_lost(self, service: CallService, mock_deps: _Deps) -> None:
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60,
            phone="+998901234567",
        )
        mock_deps.call_history.get_call_history.return_value = []
        result = await service.refresh(telegram_id=123, contact_id=456)
        assert result.state_changed is True
        mock_deps.call_state.clear_calling.assert_awaited_once()
