"""Google Sheets client — gspread + asyncio.to_thread wrapper."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import google.auth.exceptions
import gspread
import gspread.exceptions
import requests.exceptions
import stamina
import structlog
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from gspread.utils import ValueInputOption

from libs.i18n import _t

logger = structlog.get_logger(__name__)

_RETRY_ON = (
    ConnectionError,
    TimeoutError,
    gspread.exceptions.APIError,
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
    google.auth.exceptions.RefreshError,
    google.auth.exceptions.TimeoutError,
    google.auth.exceptions.TransportError,
)


class GoogleSheetsClient:
    """Async wrapper over sync gspread. APP scope — one instance shared.

    Uses two gspread clients:
    - ``_gc`` (service account) — for all read/write operations
    - ``_gc_oauth`` (OAuth2 user) — only for ``create_spreadsheet()``
      because service accounts have Drive quota=0 since 2024
    """

    __slots__ = ("_gc", "_gc_oauth", "_spreadsheets")

    def __init__(
        self,
        service_account_path: str,
        *,
        oauth_client_id: str = "",
        oauth_client_secret: str = "",
        oauth_refresh_token: str = "",
    ) -> None:
        self._gc = gspread.service_account(filename=service_account_path)
        self._gc_oauth: gspread.Client | None = None
        if oauth_client_id and oauth_client_secret and oauth_refresh_token:
            creds = Credentials(
                token=None,
                refresh_token=oauth_refresh_token,
                client_id=oauth_client_id,
                client_secret=oauth_client_secret,
                token_uri="https://oauth2.googleapis.com/token",
            )
            creds.refresh(Request())
            self._gc_oauth = gspread.authorize(creds)
            logger.info("google_sheets_oauth_initialized")
        self._spreadsheets: dict[str, gspread.Spreadsheet] = {}
        logger.info("google_sheets_client_initialized")

    async def _get_spreadsheet(self, spreadsheet_id: str) -> gspread.Spreadsheet:
        """Get spreadsheet, cached by ID."""
        if spreadsheet_id not in self._spreadsheets:
            self._spreadsheets[spreadsheet_id] = await asyncio.to_thread(
                self._gc.open_by_key,
                spreadsheet_id,
            )
        return self._spreadsheets[spreadsheet_id]

    async def _with_evict[T](
        self,
        spreadsheet_id: str,
        fn: Callable[..., Awaitable[T]],
    ) -> T:
        """Run fn; on _RETRY_ON error evict cache so next retry loads fresh."""
        try:
            return await fn()
        except _RETRY_ON:
            self._spreadsheets.pop(spreadsheet_id, None)
            raise

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def create_spreadsheet(
        self,
        title: str,
        folder_id: str = "",
    ) -> str:
        """Create new spreadsheet, return spreadsheet_id.

        Uses OAuth2 client (user quota) when available,
        falls back to service account.
        """
        gc = self._gc_oauth or self._gc
        kwargs: dict[str, str] = {}
        if folder_id:
            kwargs["folder_id"] = folder_id
        sh = await asyncio.to_thread(gc.create, title, **kwargs)
        logger.info("spreadsheet_created", spreadsheet_id=sh.id, title=title)
        return sh.id

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def share(self, spreadsheet_id: str, email: str, role: str) -> None:
        """Share spreadsheet with email (reader/writer/owner)."""
        sh = await self._get_spreadsheet(spreadsheet_id)

        async def _op() -> None:
            await asyncio.to_thread(
                sh.share,
                email,
                perm_type="user",
                role=role,
            )

        await self._with_evict(spreadsheet_id, _op)
        logger.debug(
            "spreadsheet_shared",
            spreadsheet_id=spreadsheet_id,
            email=email,
            role=role,
        )

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def setup_header(
        self,
        spreadsheet_id: str,
        headers: list[str],
        sheet_title: str = "",
    ) -> None:
        """Write header row, freeze, bold, filter. Rename if title given."""
        sh = await self._get_spreadsheet(spreadsheet_id)
        ws = sh.sheet1

        def _setup(worksheet: gspread.Worksheet, hdr: list[str], title: str) -> None:
            if title:
                worksheet.update_title(title)
            worksheet.append_row(hdr, value_input_option=ValueInputOption.raw)
            worksheet.freeze(rows=1)
            worksheet.format("1:1", {"textFormat": {"bold": True}})
            worksheet.set_basic_filter()
            worksheet.resize(cols=len(hdr))

        await self._with_evict(
            spreadsheet_id,
            lambda: asyncio.to_thread(_setup, ws, headers, sheet_title),
        )
        logger.debug("spreadsheet_header_setup", spreadsheet_id=spreadsheet_id)

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def ensure_sheet(
        self,
        spreadsheet_id: str,
        sheet_title: str,
        headers: list[str],
    ) -> None:
        """Create a named sheet with headers if it doesn't exist."""
        sh = await self._get_spreadsheet(spreadsheet_id)

        def _setup(title: str, hdr: list[str]) -> None:
            existing = [ws.title for ws in sh.worksheets()]
            if title in existing:
                return
            ws = sh.add_worksheet(
                title=title,
                rows=100,
                cols=len(hdr),
            )
            ws.append_row(hdr, value_input_option=ValueInputOption.raw)
            ws.freeze(rows=1)
            ws.format("1:1", {"textFormat": {"bold": True}})
            ws.set_basic_filter()

        await self._with_evict(
            spreadsheet_id,
            lambda: asyncio.to_thread(_setup, sheet_title, headers),
        )
        logger.debug(
            "sheet_ensured",
            spreadsheet_id=spreadsheet_id,
            sheet_title=sheet_title,
        )

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def append_to_sheet(
        self,
        spreadsheet_id: str,
        sheet_title: str,
        row: list[str],
    ) -> None:
        """Append data row to a named sheet (not sheet1)."""
        sh = await self._get_spreadsheet(spreadsheet_id)

        def _append(title: str) -> None:
            ws = sh.worksheet(title)
            ws.append_row(row, value_input_option=ValueInputOption.raw)

        await self._with_evict(
            spreadsheet_id,
            lambda: asyncio.to_thread(_append, sheet_title),
        )
        logger.debug(
            "sheet_row_appended",
            spreadsheet_id=spreadsheet_id,
            sheet_title=sheet_title,
        )

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def append_row(
        self,
        spreadsheet_id: str,
        row: list[str],
        *,
        expected_title: str = "",
        expected_cols: int = 0,
    ) -> None:
        """Append data row to first sheet. Auto-migrates old sheet names."""
        sh = await self._get_spreadsheet(spreadsheet_id)
        ws = sh.sheet1

        def _append(worksheet: gspread.Worksheet) -> None:
            # Auto-migrate: rename default sheet name and trim columns
            if expected_title and worksheet.title in {"Лист1", "Sheet1"}:
                old_title = worksheet.title
                worksheet.update_title(expected_title)
                if expected_cols:
                    worksheet.resize(cols=expected_cols)
                logger.info(
                    "sheet_migrated",
                    spreadsheet_id=spreadsheet_id,
                    old_title=old_title,
                    new_title=expected_title,
                )
            worksheet.append_row(row, value_input_option=ValueInputOption.raw)

        await self._with_evict(
            spreadsheet_id,
            lambda: asyncio.to_thread(_append, ws),
        )
        logger.debug("spreadsheet_row_appended", spreadsheet_id=spreadsheet_id)

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def find_filter_view(
        self,
        spreadsheet_id: str,
        *,
        title: str = "",
    ) -> int | None:
        """Find an existing filter view by title. Returns ID or None."""
        sh = await self._get_spreadsheet(spreadsheet_id)
        search_titles = (
            {title} if title
            else {"Сегодня", "Bugun"}
        )

        def _find(spreadsheet: gspread.Spreadsheet) -> int | None:
            metadata = spreadsheet.fetch_sheet_metadata()
            for sheet in metadata.get("sheets", []):
                for fv in sheet.get("filterViews", []):
                    if fv.get("title") in search_titles:
                        return fv["filterViewId"]
            return None

        result = await self._with_evict(
            spreadsheet_id,
            lambda: asyncio.to_thread(_find, sh),
        )
        if result is not None:
            logger.debug(
                "filter_view_found",
                spreadsheet_id=spreadsheet_id,
                filter_view_id=result,
            )
        return result

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def create_filter_view(
        self,
        spreadsheet_id: str,
        *,
        date: str,
        filter_title: str = "",
    ) -> int:
        """Create a named filter view on the first sheet. Returns filter_view_id."""
        sh = await self._get_spreadsheet(spreadsheet_id)
        ws = sh.sheet1
        title = filter_title or _t(ru="Сегодня", uz="Bugun")

        def _create(spreadsheet: gspread.Spreadsheet, sheet_id: int) -> int:
            body = {
                "requests": [
                    {
                        "addFilterView": {
                            "filter": {
                                "title": title,
                                "range": {
                                    "sheetId": sheet_id,
                                    "startRowIndex": 0,
                                },
                                "criteria": {
                                    "0": {
                                        "condition": {
                                            "type": "TEXT_EQ",
                                            "values": [
                                                {"userEnteredValue": date},
                                            ],
                                        },
                                    },
                                },
                            },
                        },
                    }
                ],
            }
            result = spreadsheet.batch_update(body)
            fv_id: int = result["replies"][0]["addFilterView"]["filter"]["filterViewId"]
            return fv_id

        view_id = await self._with_evict(
            spreadsheet_id,
            lambda: asyncio.to_thread(_create, sh, ws.id),
        )
        logger.debug(
            "filter_view_created",
            spreadsheet_id=spreadsheet_id,
            filter_view_id=view_id,
        )
        return view_id

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def update_filter_view_date(
        self,
        spreadsheet_id: str,
        *,
        filter_view_id: int,
        date: str,
    ) -> None:
        """Update an existing filter view to show only the given date."""
        sh = await self._get_spreadsheet(spreadsheet_id)

        def _update(spreadsheet: gspread.Spreadsheet) -> None:
            body = {
                "requests": [
                    {
                        "updateFilterView": {
                            "filter": {
                                "filterViewId": filter_view_id,
                                "criteria": {
                                    "0": {
                                        "condition": {
                                            "type": "TEXT_EQ",
                                            "values": [
                                                {"userEnteredValue": date},
                                            ],
                                        },
                                    },
                                },
                            },
                            "fields": "criteria",
                        },
                    }
                ],
            }
            spreadsheet.batch_update(body)

        await self._with_evict(
            spreadsheet_id,
            lambda: asyncio.to_thread(_update, sh),
        )
        logger.debug(
            "filter_view_date_updated",
            spreadsheet_id=spreadsheet_id,
            filter_view_id=filter_view_id,
            date=date,
        )
