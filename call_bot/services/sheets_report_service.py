"""SheetsReportService — Google Sheets disposition sync."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import gspread.exceptions
import requests.exceptions
import structlog

from call_bot.errors import NoEmailError
from call_bot.features.trainee.templates import (
    ContactCardTemplates,
    DispositionTemplates,
)
from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from libs.common.timezone import now_kyiv
from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient
from libs.google_sheets.call_report import (
    build_potential_row,
    build_row,
    headers,
    potential_headers,
    potential_sheet_title,
    results_sheet_title,
    spreadsheet_title,
)
from libs.i18n import _blood_type_display, _city_display
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[None]] = set()
_creation_locks: dict[int, asyncio.Lock] = {}
_SHEETS_RETRY_ON = (
    ConnectionError,
    TimeoutError,
    gspread.exceptions.APIError,
    requests.exceptions.ConnectionError,
)
_POTENTIAL_DISPOSITIONS: frozenset[str] = frozenset(
    {
        "wants_program",
        "thinking",
        "manually_added",
    }
)
_last_filter_date: dict[int, str] = {}
_filter_view_ids: dict[str, int] = {}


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
        *,
        primary_phone: str,
        notify: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        """Write row to Sheets. Raises NoEmailError if email not set.

        All Sheets API calls run in a background task — handler returns
        immediately.  First disposition creates the spreadsheet under
        ``asyncio.Lock`` to prevent double creation.
        """
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)

        if manager is None or not manager.email:
            raise NoEmailError(
                manager_id=manager.id if manager else 0,
            )

        # Build row while REQUEST scope alive + _lang_var set
        disposition_text = DispositionTemplates.selected_text(disposition)
        unitalk_text = ContactCardTemplates.call_result_text(
            unitalk_state=call_state.result.value if call_state.result else "UNKNOWN",
            seconds_talk=call_state.seconds_talk,
            cause=call_state.cause or 0,
        )
        result_val = call_state.result.value if call_state.result else "UNKNOWN"
        unitalk_code = f"{result_val}:{call_state.cause or ''}"

        row = build_row(
            phone=primary_phone,
            name=contact.name,
            city=_city_display(contact.city),
            age=contact.age,
            height=contact.height,
            weight=contact.weight,
            children_count=contact.children_count,
            cesarean_count=(
                str(contact.cesarean_count)
                if contact.cesarean_count is not None
                else None
            ),
            blood_type=_blood_type_display(contact.blood_type),
            disposition_text=disposition_text,
            seconds_talk=call_state.seconds_talk,
            unitalk_code=unitalk_code,
            unitalk_text=unitalk_text,
        )

        # Build potential row if disposition qualifies
        p_row: list[str] | None = None
        if disposition in _POTENTIAL_DISPOSITIONS:
            p_icon = DispositionTemplates.sheets_potential_icon(disposition)
            p_row = build_potential_row(
                phone=primary_phone,
                name=contact.name,
                city=_city_display(contact.city),
                age=contact.age,
                height=contact.height,
                weight=contact.weight,
                children_count=contact.children_count,
                cesarean_count=(
                    str(contact.cesarean_count)
                    if contact.cesarean_count is not None
                    else None
                ),
                blood_type=_blood_type_display(contact.blood_type),
                disposition_text=p_icon,
            )

        sid = manager.spreadsheet_id

        if not sid:
            self._schedule_create_and_append(
                telegram_id=telegram_id,
                manager_id=manager.id,
                email=manager.email,
                manager_name=manager.pseudonym,
                row=row,
                potential_row=p_row,
                notify=notify,
            )
        else:
            self._schedule_append(
                sid,
                contact.id,
                row,
                telegram_id=telegram_id,
            )
            if p_row:
                self._schedule_potential_append(sid, contact.id, p_row)

    async def report_manual_add(
        self,
        *,
        telegram_id: int,
        name: str | None,
        phone: str,
        city: str | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: str | None = None,
    ) -> None:
        """Write manually added contact to Потенциальные sheet.

        Called from POST /api/webapp/contact as background task.
        No Результаты row — no call happened.
        """
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)
        if manager is None or not manager.email:
            raise NoEmailError(manager_id=manager.id if manager else 0)

        p_row = build_potential_row(
            phone=phone,
            name=name,
            city=city,
            age=age,
            height=height,
            weight=weight,
            children_count=children_count,
            cesarean_count=(
                str(cesarean_count) if cesarean_count is not None else None
            ),
            blood_type=blood_type,
            disposition_text="➕",
        )

        sid = manager.spreadsheet_id
        if sid:
            self._schedule_potential_append(sid, 0, p_row)
        else:
            logger.error(
                "manual_add_no_spreadsheet",
                telegram_id=telegram_id,
            )

    def _schedule_append(
        self,
        sid: str,
        contact_id: int,
        row: list[str],
        *,
        telegram_id: int = 0,
    ) -> None:
        """Fire-and-forget: append row to existing spreadsheet."""
        sheets = self._sheets

        async def _task() -> None:
            try:
                await sheets.append_row(
                    sid,
                    row,
                    expected_title=results_sheet_title(),
                    expected_cols=len(headers()),
                )
            except _SHEETS_RETRY_ON:
                logger.exception("sheets_append_failed", contact_id=contact_id)
            except Exception:
                logger.exception("sheets_append_unexpected", contact_id=contact_id)
            # Update daily filter (best-effort)
            if telegram_id:
                await _try_update_filter(sheets, sid, telegram_id)

        task = asyncio.create_task(_task(), name=f"sheets-{contact_id}")
        _pending.add(task)
        task.add_done_callback(_pending.discard)

    def _schedule_potential_append(
        self,
        sid: str,
        contact_id: int,
        row: list[str],
    ) -> None:
        """Fire-and-forget: ensure potential sheet exists + append row."""
        sheets = self._sheets
        p_hdr = potential_headers()
        p_title = potential_sheet_title()

        async def _task() -> None:
            try:
                await sheets.ensure_sheet(sid, p_title, p_hdr)
                await sheets.append_to_sheet(sid, p_title, row)
            except _SHEETS_RETRY_ON:
                logger.exception("potential_append_failed", contact_id=contact_id)
            except Exception:
                logger.exception("potential_append_unexpected", contact_id=contact_id)

        task = asyncio.create_task(_task(), name=f"potential-{contact_id}")
        _pending.add(task)
        task.add_done_callback(_pending.discard)

    def _schedule_create_and_append(
        self,
        *,
        telegram_id: int,
        manager_id: int,
        email: str,
        manager_name: str,
        row: list[str],
        potential_row: list[str] | None,
        notify: Callable[[str], Awaitable[None]] | None,
    ) -> None:
        """Fire-and-forget: create spreadsheet -> share -> header -> append."""
        sheets = self._sheets
        mgr_reader = self._manager_reader
        mgr_writer = self._manager_writer
        owner_email = self._settings.sheets_manager_email
        folder_id = self._settings.sheets_folder_id
        title = spreadsheet_title(manager_name)
        hdr = headers()

        p_title = potential_sheet_title()

        async def _append_potential(sid: str) -> None:
            if potential_row:
                p_hdr = potential_headers()
                await sheets.ensure_sheet(sid, p_title, p_hdr)
                await sheets.append_to_sheet(sid, p_title, potential_row)

        async def _task() -> None:
            lock = _creation_locks.setdefault(telegram_id, asyncio.Lock())
            async with lock:
                try:
                    # Re-check: another task may have created while waiting
                    fresh = await mgr_reader.get_by_telegram_id(telegram_id)
                    if fresh and fresh.spreadsheet_id:
                        await sheets.append_row(
                            fresh.spreadsheet_id,
                            row,
                            expected_title=results_sheet_title(),
                            expected_cols=len(hdr),
                        )
                        await _append_potential(fresh.spreadsheet_id)
                        return

                    new_sid = await sheets.create_spreadsheet(
                        title,
                        folder_id=folder_id,
                    )
                    await mgr_writer.update_spreadsheet_id(manager_id, new_sid)
                    logger.info(
                        "sheets_created_for_manager",
                        manager_id=manager_id,
                        spreadsheet_id=new_sid,
                    )
                    await sheets.share(new_sid, email, "reader")
                    if owner_email and owner_email != email:
                        await sheets.share(new_sid, owner_email, "reader")
                    await sheets.setup_header(
                        new_sid,
                        hdr,
                        sheet_title=results_sheet_title(),
                    )
                    # Create daily filter view (best-effort)
                    today = now_kyiv().strftime("%d.%m.%Y")
                    try:
                        fv_id = await sheets.create_filter_view(
                            new_sid,
                            date=today,
                        )
                        _filter_view_ids[new_sid] = fv_id
                        _last_filter_date[telegram_id] = today
                    except Exception:
                        logger.exception(
                            "filter_view_create_failed",
                            spreadsheet_id=new_sid,
                        )
                    await sheets.append_row(new_sid, row)
                    await _append_potential(new_sid)

                    if notify:
                        try:
                            await notify(DispositionTemplates.sheets_created())
                        except Exception:
                            logger.warning(
                                "sheets_notify_failed",
                                manager_id=manager_id,
                            )
                except _SHEETS_RETRY_ON:
                    logger.exception(
                        "sheets_create_failed",
                        manager_id=manager_id,
                    )
                finally:
                    _creation_locks.pop(telegram_id, None)

        task = asyncio.create_task(
            _task(),
            name=f"sheets-create-{telegram_id}",
        )
        _pending.add(task)
        task.add_done_callback(_pending.discard)


async def _try_update_filter(
    sheets: GoogleSheetsClient,
    sid: str,
    telegram_id: int,
) -> None:
    """Update filter view date if the day changed. Best-effort."""
    today = now_kyiv().strftime("%d.%m.%Y")
    if _last_filter_date.get(telegram_id) == today:
        return
    fv_id = _filter_view_ids.get(sid)
    try:
        if fv_id is None:
            # Try to find existing filter view first (survives restarts)
            fv_id = await sheets.find_filter_view(sid)
            if fv_id is None:
                # No existing — create new
                fv_id = await sheets.create_filter_view(sid, date=today)
                logger.info(
                    "filter_view_created_on_first_call",
                    spreadsheet_id=sid,
                    telegram_id=telegram_id,
                    filter_view_id=fv_id,
                )
            else:
                # Found existing — update its date
                await sheets.update_filter_view_date(
                    sid, filter_view_id=fv_id, date=today,
                )
            _filter_view_ids[sid] = fv_id
        else:
            await sheets.update_filter_view_date(
                sid,
                filter_view_id=fv_id,
                date=today,
            )
            logger.info(
                "filter_view_date_updated",
                spreadsheet_id=sid,
                telegram_id=telegram_id,
                date=today,
            )
        _last_filter_date[telegram_id] = today
    except Exception:
        logger.exception(
            "filter_view_update_failed",
            spreadsheet_id=sid,
            telegram_id=telegram_id,
        )
