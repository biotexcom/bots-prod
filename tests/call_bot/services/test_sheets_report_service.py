"""Tests for SheetsReportService."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import NoEmailError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from call_bot.services.sheets_report_service import SheetsReportService


@pytest.fixture
def mock_deps():
    class Deps:
        sheets = AsyncMock()
        manager_reader = AsyncMock()
        manager_writer = AsyncMock()

    return Deps()


@pytest.fixture
def settings():
    s = AsyncMock()
    s.sheets_folder_id = "folder_123"
    s.sheets_manager_email = "owner@example.com"
    return s


@pytest.fixture
def contact():
    from datetime import UTC, datetime

    from call_bot.models.contact import Contact

    return Contact(
        id=1,
        phone="+998901234567",
        name="Test",
        city="Tashkent",
        age=25,
        height=165,
        weight=55,
        children_count=1,
        cesarean_count=None,
        blood_type=None,
        created_at=datetime.now(tz=UTC),
        updated_at=datetime.now(tz=UTC),
    )


@pytest.fixture
def call_state():
    return ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16)


@pytest.fixture
def service(mock_deps, settings):
    return SheetsReportService(
        sheets=mock_deps.sheets,
        manager_reader=mock_deps.manager_reader,
        manager_writer=mock_deps.manager_writer,
        settings=settings,
    )


class TestSheetsReportServiceReport:
    async def test_no_manager_raises_no_email(
        self, service, mock_deps, contact, call_state
    ):
        mock_deps.manager_reader.get_by_telegram_id.return_value = None

        with pytest.raises(NoEmailError):
            await service.report(123, contact, call_state, "wants_program")

    async def test_manager_without_email_raises_no_email(
        self,
        service,
        mock_deps,
        contact,
        call_state,
    ):
        manager = AsyncMock()
        manager.email = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        with pytest.raises(NoEmailError):
            await service.report(123, contact, call_state, "wants_program")

    async def test_creates_spreadsheet_on_first_call(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(123, contact, call_state, "wants_program")
        # Drain background tasks (create + share + header run in create_task)
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.create_spreadsheet.assert_awaited_once()
        mock_deps.sheets.share.assert_awaited()
        mock_deps.sheets.setup_header.assert_awaited_once()
        mock_deps.manager_writer.update_spreadsheet_id.assert_awaited_once_with(
            5,
            "sheet_abc",
        )

    async def test_existing_spreadsheet_skips_create(
        self,
        service,
        mock_deps,
        contact,
        call_state,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(123, contact, call_state, "wants_program")
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.create_spreadsheet.assert_not_awaited()
        mock_deps.sheets.append_row.assert_awaited_once()

    async def test_shares_with_owner_email(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(123, contact, call_state, "wants_program")
        # Drain background tasks (share + header run in create_task)
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        share_calls = mock_deps.sheets.share.call_args_list
        emails = [c.args[1] for c in share_calls]
        assert "trainee@test.com" in emails
        assert "owner@example.com" in emails

    async def test_first_disposition_does_not_await_create(
        self, service, mock_deps, contact, call_state, settings,
    ):
        """report() returns immediately — create_spreadsheet runs in background."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(123, contact, call_state, "wants_program")
        # create_spreadsheet NOT called yet (runs in background task)
        mock_deps.sheets.create_spreadsheet.assert_not_awaited()
        # Drain background tasks
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )
        # NOW it was called
        mock_deps.sheets.create_spreadsheet.assert_awaited_once()

    async def test_first_disposition_calls_notify(
        self, service, mock_deps, contact, call_state, settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"
        notify = AsyncMock()

        await service.report(123, contact, call_state, "wants_program", notify=notify)
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        notify.assert_awaited_once()

    async def test_existing_spreadsheet_no_notify(
        self, service, mock_deps, contact, call_state,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager
        notify = AsyncMock()

        await service.report(123, contact, call_state, "wants_program", notify=notify)
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        notify.assert_not_awaited()
        mock_deps.sheets.append_row.assert_awaited_once()

    async def test_background_sheets_error_logged(
        self, service, mock_deps, contact, call_state, settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.side_effect = ConnectionError("timeout")

        # Should NOT raise — error is in background task
        await service.report(123, contact, call_state, "wants_program")
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.create_spreadsheet.assert_awaited_once()
        mock_deps.sheets.append_row.assert_not_awaited()
