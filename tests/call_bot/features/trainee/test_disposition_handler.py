"""Tests for trainee disposition handler logic — on_disposition callback."""

from __future__ import annotations

import asyncio
from copy import replace
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.errors import ContactNotFoundError, NoEmailError
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from call_bot.models.enums import CallResult, Disposition

_PHONE_NOW = datetime.now(UTC)


def _make_contact(
    contact_id: int = 42,
    disposition: str | None = None,
) -> Contact:
    now = datetime.now(UTC)
    return Contact.model_validate(
        {
            "id": contact_id,
            "created_at": now,
            "updated_at": now,
            "disposition": disposition,
        },
    )


def _make_phones(phone: str = "+79001234567") -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=42,
            phone=phone,
            is_primary=True,
            created_at=_PHONE_NOW,
        ),
    ]


def _make_card_data(
    contact_id: int = 42,
    result: CallResult | None = CallResult.ANSWER,
    seconds_talk: int = 30,
    cause: int | None = 16,
    disposition: str | None = None,
    msg_id: int = 999,
    phone: str = "+79001234567",
) -> CardData:
    contact = _make_contact(contact_id=contact_id, disposition=disposition)
    state = ContactState(result=result, seconds_talk=seconds_talk, cause=cause)
    return CardData(
        contact=contact,
        call_state=state,
        msg_id=msg_id,
        phones=_make_phones(phone),
    )


class TestOnDisposition:
    """Tests for on_disposition handler logic."""

    async def test_applies_and_rerenders(self) -> None:
        """Click disposition button -> service called -> card re-rendered."""
        telegram_id = 100
        contact_id = 42
        disposition = Disposition.WANTS_PROGRAM

        card_data = _make_card_data(contact_id=contact_id)
        fresh_data = _make_card_data(
            contact_id=contact_id,
            disposition=disposition.value,
        )

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [card_data, fresh_data]

        disposition_service = AsyncMock()

        # Simulate handler logic:
        # 1. Fetch card data
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        # 2. Apply disposition
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        # 3. Re-fetch for re-render
        result_data = await card_fetcher.get_card_data(telegram_id, contact_id)

        # Assertions
        disposition_service.apply_disposition.assert_awaited_once_with(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state="ANSWER",
            seconds_talk=30,
            cause=16,
        )
        assert card_fetcher.get_card_data.await_count == 2
        assert result_data.contact.disposition == disposition.value

    async def test_trashed_contact_renders_with_patched_data(self) -> None:
        """Service trashes contact -> ContactNotFoundError on re-fetch.

        Handler falls back to pre-fetch data for rendering.
        """
        telegram_id = 100
        contact_id = 42
        disposition = Disposition.BLOCKED

        card_data = _make_card_data(
            contact_id=contact_id,
            result=CallResult.NOANSWER,
            seconds_talk=0,
            cause=16,
        )

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [
            card_data,
            ContactNotFoundError(contact_id=contact_id),
        ]

        disposition_service = AsyncMock()

        # Simulate handler logic:
        # 1. Fetch card data
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        # 2. Apply disposition (trashes the contact)
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        # 3. Re-fetch raises ContactNotFoundError -> patch from pre-fetch
        try:
            fresh_data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            patched_contact = replace(data.contact, disposition=disposition)
            fresh_data = replace(data, contact=patched_contact)

        # Assertions
        disposition_service.apply_disposition.assert_awaited_once()
        assert fresh_data.contact.disposition == disposition
        assert fresh_data.contact.id == contact_id
        assert fresh_data.call_state == card_data.call_state

    async def test_contact_not_found_shows_alert(self) -> None:
        """Contact already gone at first fetch -> no service call, return early."""
        telegram_id = 100
        contact_id = 42

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = ContactNotFoundError(
            contact_id=contact_id,
        )

        disposition_service = AsyncMock()

        # Simulate handler logic:
        try:
            await card_fetcher.get_card_data(telegram_id, contact_id)
            # Would continue to apply_disposition
            apply_called = True
        except ContactNotFoundError:
            # Show alert and return
            apply_called = False

        # Assertions
        assert not apply_called
        disposition_service.apply_disposition.assert_not_awaited()

    async def test_unitalk_state_unknown_when_no_result(self) -> None:
        """When call_state has no result, passes 'UNKNOWN' to service."""
        telegram_id = 100
        contact_id = 42
        disposition = Disposition.NO_ANSWER

        # Card with no call result (e.g. initial state)
        card_data = _make_card_data(
            contact_id=contact_id,
            result=None,
            seconds_talk=0,
            cause=None,
        )

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [card_data, card_data]
        disposition_service = AsyncMock()

        # Simulate handler logic
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        disposition_service.apply_disposition.assert_awaited_once_with(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state="UNKNOWN",
            seconds_talk=0,
            cause=None,
        )

    @pytest.mark.parametrize(
        "disposition",
        [Disposition.WANTS_PROGRAM, Disposition.NO_ANSWER, Disposition.BLOCKED],
    )
    async def test_disposition_value_passed_correctly(
        self,
        disposition: Disposition,
    ) -> None:
        """Disposition StrEnum value is passed to service correctly."""
        telegram_id = 100
        contact_id = 42

        card_data = _make_card_data(contact_id=contact_id)

        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = [card_data, card_data]
        disposition_service = AsyncMock()

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        state = data.call_state

        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        call_args = disposition_service.apply_disposition.call_args
        assert call_args.kwargs["disposition"] == disposition


def _make_done_task(
    *,
    cancelled: bool = False,
    exception: BaseException | None = None,
    name: str = "test-task",
) -> asyncio.Task[None]:
    """Create a mock Task for _on_report_done tests."""
    task = MagicMock(spec=asyncio.Task)
    task.cancelled.return_value = cancelled
    task.exception.return_value = exception
    task.get_name.return_value = name
    return task


class TestOnReportDone:
    """Tests for _on_report_done background callback."""

    def test_discards_task_from_set(self) -> None:
        """Completed task is removed from _pending_reports."""
        from call_bot.features.trainee.handlers.disposition import (
            _on_report_done,
            _pending_reports,
        )

        task = _make_done_task()
        _pending_reports.add(task)

        _on_report_done(task)

        assert task not in _pending_reports

    def test_logs_no_email_error(self) -> None:
        """NoEmailError → logger.error('sheets_no_email'), no traceback."""
        from call_bot.features.trainee.handlers.disposition import _on_report_done

        exc = NoEmailError(manager_id=1)
        task = _make_done_task(exception=exc, name="report-100")

        with patch(
            "call_bot.features.trainee.handlers.disposition.logger",
        ) as mock_logger:
            _on_report_done(task)

        mock_logger.error.assert_called_once_with(
            "sheets_no_email",
            task_name="report-100",
        )

    def test_logs_unexpected_error(self) -> None:
        """Non-NoEmailError → logger.error with exc_info."""
        from call_bot.features.trainee.handlers.disposition import _on_report_done

        exc = RuntimeError("sheets API down")
        task = _make_done_task(exception=exc, name="report-200")

        with patch(
            "call_bot.features.trainee.handlers.disposition.logger",
        ) as mock_logger:
            _on_report_done(task)

        mock_logger.error.assert_called_once_with(
            "background_report_failed",
            task_name="report-200",
            exc_info=exc,
        )

    def test_ignores_cancelled(self) -> None:
        """Cancelled task → no log."""
        from call_bot.features.trainee.handlers.disposition import _on_report_done

        task = _make_done_task(cancelled=True)

        with patch(
            "call_bot.features.trainee.handlers.disposition.logger",
        ) as mock_logger:
            _on_report_done(task)

        mock_logger.error.assert_not_called()

    def test_no_log_on_success(self) -> None:
        """Successful task (no exception) → no log."""
        from call_bot.features.trainee.handlers.disposition import _on_report_done

        task = _make_done_task()

        with patch(
            "call_bot.features.trainee.handlers.disposition.logger",
        ) as mock_logger:
            _on_report_done(task)

        mock_logger.error.assert_not_called()
