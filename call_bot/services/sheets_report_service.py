"""SheetsReportService — Google Sheets disposition sync."""

from __future__ import annotations

import asyncio

import gspread.exceptions
import structlog

from call_bot.errors import NoEmailError
from call_bot.features.trainee.templates import (
    ContactCardTemplates,
    DispositionTemplates,
)
from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient
from libs.google_sheets.call_report import build_row, headers, spreadsheet_title
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[None]] = set()
_creation_locks: dict[int, asyncio.Lock] = {}
_SHEETS_RETRY_ON = (ConnectionError, TimeoutError, gspread.exceptions.APIError)


class SheetsReportService:
    """Write disposition result to manager's personal Google Sheets."""

    __slots__ = ("_manager_reader", "_manager_writer", "_settings", "_sheets")

    def __init__(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        settings: Settings,
    ) -> None:
        self._sheets = sheets
        self._manager_reader = manager_reader
        self._manager_writer = manager_writer
        self._settings = settings

    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
    ) -> None:
        """Write row to Sheets. Raises NoEmailError if email not set."""
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)

        if manager is None or not manager.email:
            raise NoEmailError(
                manager_id=manager.id if manager else 0,
            )

        disposition_text = DispositionTemplates.selected_text(disposition)
        unitalk_text = ContactCardTemplates.call_result_text(
            unitalk_state=call_state.result.value if call_state.result else "UNKNOWN",
            seconds_talk=call_state.seconds_talk,
            cause=call_state.cause or 0,
        )
        result_val = call_state.result.value if call_state.result else "UNKNOWN"
        unitalk_code = f"{result_val}:{call_state.cause or ''}"

        row = build_row(
            phone=contact.phone,
            name=contact.name,
            city=contact.city,
            age=contact.age,
            height=contact.height,
            weight=contact.weight,
            children_count=contact.children_count,
            cesarean_count=(
                str(contact.cesarean_count.value) if contact.cesarean_count else None
            ),
            blood_type=contact.blood_type,
            disposition_text=disposition_text,
            seconds_talk=call_state.seconds_talk,
            unitalk_code=unitalk_code,
            unitalk_text=unitalk_text,
        )

        sid = manager.spreadsheet_id

        if not sid:
            try:
                sid = await self._sheets.create_spreadsheet(
                    spreadsheet_title(manager.name),
                    folder_id=self._settings.sheets_folder_id,
                )
                await self._manager_writer.update_spreadsheet_id(manager.id, sid)
                logger.info(
                    "sheets_created_for_manager",
                    manager_id=manager.id,
                    spreadsheet_id=sid,
                )
                # Background: share + header (slow, ~8 sec)
                manager_id = manager.id
                email = manager.email
                owner_email = self._settings.sheets_manager_email
                sheets = self._sheets
                new_sid = sid  # capture for closure (str, not str | None)

                async def _setup_sheets() -> None:
                    lock = _creation_locks.setdefault(manager_id, asyncio.Lock())
                    async with lock:
                        try:
                            await sheets.share(new_sid, email, "reader")
                            if owner_email:
                                await sheets.share(new_sid, owner_email, "reader")
                            await sheets.setup_header(new_sid, headers())
                        except _SHEETS_RETRY_ON:
                            logger.exception(
                                "sheets_setup_failed", manager_id=manager_id,
                            )
                        finally:
                            _creation_locks.pop(manager_id, None)

                setup_task = asyncio.create_task(
                    _setup_sheets(), name=f"sheets-setup-{manager.id}",
                )
                _pending.add(setup_task)
                setup_task.add_done_callback(_pending.discard)
            except _SHEETS_RETRY_ON:
                logger.exception("sheets_create_failed", manager_id=manager.id)
                sid = None

        if sid:
            task = asyncio.create_task(
                self._sheets.append_row(sid, row),
                name=f"sheets-{contact.id}",
            )
            _pending.add(task)
            task.add_done_callback(_pending.discard)
