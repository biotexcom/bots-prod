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
        name="Test",
        city="Ташкент",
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
            await service.report(
                123,
                contact,
                call_state,
                "wants_program",
                primary_phone="+998901234567",
            )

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
            await service.report(
                123,
                contact,
                call_state,
                "wants_program",
                primary_phone="+998901234567",
            )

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
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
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
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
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
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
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
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        """report() returns immediately — create_spreadsheet runs in background."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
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
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"
        notify = AsyncMock()

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
            notify=notify,
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        notify.assert_awaited_once()

    async def test_existing_spreadsheet_no_notify(
        self,
        service,
        mock_deps,
        contact,
        call_state,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager
        notify = AsyncMock()

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
            notify=notify,
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        notify.assert_not_awaited()
        mock_deps.sheets.append_row.assert_awaited_once()

    async def test_background_sheets_error_logged(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.side_effect = ConnectionError("timeout")

        # Should NOT raise — error is in background task
        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.create_spreadsheet.assert_awaited_once()
        mock_deps.sheets.append_row.assert_not_awaited()

    async def test_race_condition_recheck_uses_existing(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        """If another task created the sheet while waiting for lock, just append."""
        manager_no_sid = AsyncMock()
        manager_no_sid.email = "trainee@test.com"
        manager_no_sid.pseudonym = "Trainee"
        manager_no_sid.spreadsheet_id = None
        manager_no_sid.id = 5

        manager_with_sid = AsyncMock()
        manager_with_sid.email = "trainee@test.com"
        manager_with_sid.spreadsheet_id = "already_created"
        manager_with_sid.id = 5

        mock_deps.manager_reader.get_by_telegram_id.side_effect = [
            manager_no_sid,  # initial call in report()
            manager_with_sid,  # re-check inside lock
        ]

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.create_spreadsheet.assert_not_awaited()
        mock_deps.sheets.append_row.assert_awaited_once()
        assert mock_deps.sheets.append_row.call_args.args[0] == "already_created"

    async def test_no_owner_email_skips_owner_share(
        self,
        service,
        mock_deps,
        contact,
        call_state,
    ):
        """When sheets_manager_email is empty, only share with trainee."""
        settings_no_owner = AsyncMock()
        settings_no_owner.sheets_folder_id = "folder_123"
        settings_no_owner.sheets_manager_email = None

        svc = SheetsReportService(
            sheets=mock_deps.sheets,
            manager_reader=mock_deps.manager_reader,
            manager_writer=mock_deps.manager_writer,
            settings=settings_no_owner,
        )

        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_new"

        await svc.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        # Only one share call (trainee), not two
        assert mock_deps.sheets.share.await_count == 1
        mock_deps.sheets.share.assert_awaited_once_with(
            "sheet_new",
            "trainee@test.com",
            "reader",
        )

    async def test_first_disposition_appends_row_after_header(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        """First disposition: append_row must be called after header setup."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        call_order: list[str] = []
        mock_deps.sheets.setup_header.side_effect = lambda *a, **kw: call_order.append(
            "header"
        )
        mock_deps.sheets.append_row.side_effect = lambda *a, **kw: call_order.append(
            "append"
        )

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        assert "header" in call_order
        assert "append" in call_order
        assert call_order.index("header") < call_order.index("append")


class TestPotentialSheet:
    async def test_wants_program_appends_to_potential(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        """wants_program disposition -> row appended to 'Потенциальные' sheet."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.append_row.assert_awaited_once()
        mock_deps.sheets.ensure_sheet.assert_awaited_once()
        mock_deps.sheets.append_to_sheet.assert_awaited_once()
        assert mock_deps.sheets.append_to_sheet.call_args.args[0] == "existing_id"

    async def test_thinking_appends_to_potential(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "thinking",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.ensure_sheet.assert_awaited_once()
        mock_deps.sheets.append_to_sheet.assert_awaited_once()

    async def test_rejected_skips_potential(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "rejected",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.append_row.assert_awaited_once()
        mock_deps.sheets.ensure_sheet.assert_not_awaited()
        mock_deps.sheets.append_to_sheet.assert_not_awaited()

    async def test_first_disposition_potential_created_with_spreadsheet(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_new"

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.create_spreadsheet.assert_awaited_once()
        mock_deps.sheets.setup_header.assert_awaited_once()
        mock_deps.sheets.append_row.assert_awaited_once()
        mock_deps.sheets.ensure_sheet.assert_awaited_once()
        mock_deps.sheets.append_to_sheet.assert_awaited_once()

    async def test_potential_row_has_12_columns(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        potential_row = mock_deps.sheets.append_to_sheet.call_args.args[2]
        assert len(potential_row) == 12

    async def test_potential_uses_correct_sheet_title(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        """ensure_sheet and append_to_sheet use 'Потенциальные', not 'Результаты'."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        ensure_title = mock_deps.sheets.ensure_sheet.call_args.args[1]
        assert ensure_title == "Потенциальные"
        append_title = mock_deps.sheets.append_to_sheet.call_args.args[1]
        assert append_title == "Потенциальные"

    async def test_potential_row_disposition_is_emoji_only_wants_program(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        """Potential sheet 'Qaror' column must contain emoji icon, not full text."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "wants_program",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        potential_row = mock_deps.sheets.append_to_sheet.call_args.args[2]
        # disposition column is last — must be the emoji icon, not full text
        assert "🟢" in potential_row
        assert "Хочет в программу" not in potential_row
        assert "Dasturga xohlaydi" not in potential_row

    async def test_potential_row_disposition_is_emoji_only_thinking(
        self,
        service,
        mock_deps,
        contact,
        call_state,
        settings,
    ):
        """'thinking' disposition in potential sheet uses emoji only."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.pseudonym = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(
            123,
            contact,
            call_state,
            "thinking",
            primary_phone="+998901234567",
        )
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        potential_row = mock_deps.sheets.append_to_sheet.call_args.args[2]
        assert "💬" in potential_row
        assert "Интересно, думает" not in potential_row
        assert "Qiziqarli" not in potential_row
