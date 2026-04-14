"""Unit tests for GoogleSheetsClient (mocked gspread)."""

from unittest.mock import MagicMock, patch

import pytest

from libs.google_sheets.client import GoogleSheetsClient


@pytest.fixture
def mock_gc() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(mock_gc: MagicMock) -> GoogleSheetsClient:
    with patch("libs.google_sheets.client.gspread") as mock_gspread:
        mock_gspread.service_account.return_value = mock_gc
        return GoogleSheetsClient("/fake/service_account.json")


class TestGoogleSheetsClient:
    def test_constructor_calls_service_account(self) -> None:
        with patch("libs.google_sheets.client.gspread") as mock_gspread:
            mock_gspread.service_account.return_value = MagicMock()
            GoogleSheetsClient("/path/to/key.json")
            mock_gspread.service_account.assert_called_once_with(
                filename="/path/to/key.json",
            )

    async def test_create_spreadsheet(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_sh.id = "sheet_123"
        mock_gc.create.return_value = mock_sh
        result = await client.create_spreadsheet("Test")
        assert result == "sheet_123"

    async def test_share(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.share("sheet_123", "test@gmail.com", "reader")
        mock_sh.share.assert_called_once_with(
            "test@gmail.com",
            perm_type="user",
            role="reader",
        )

    async def test_append_row(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.append_row("sheet_123", ["a", "b", "c"])
        mock_sh.sheet1.append_row.assert_called_once()

    async def test_setup_header_effects(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """setup_header batches all gspread calls in one to_thread."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.setup_header("sheet_123", ["Col1", "Col2"])
        mock_sh.sheet1.append_row.assert_called_once()
        mock_sh.sheet1.freeze.assert_called_once_with(rows=1)
        mock_sh.sheet1.format.assert_called_once()

    async def test_setup_header_resizes_columns(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """setup_header trims columns to header count."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.setup_header("sheet_123", ["A", "B", "C"])
        mock_sh.sheet1.resize.assert_called_once_with(cols=3)

    async def test_setup_header_renames_sheet(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """setup_header renames the worksheet to the given title."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.setup_header(
            "sheet_123",
            ["Col1", "Col2"],
            sheet_title="Результаты",
        )
        mock_sh.sheet1.update_title.assert_called_once_with("Результаты")

    async def test_setup_header_no_rename_when_empty(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """setup_header skips rename when sheet_title is empty."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.setup_header("sheet_123", ["Col1", "Col2"])
        mock_sh.sheet1.update_title.assert_not_called()


class TestEnsureSheet:
    async def test_ensure_sheet_creates_when_missing(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_ws_results = MagicMock()
        mock_ws_results.title = "Результаты"
        mock_sh.worksheets.return_value = [mock_ws_results]
        mock_new_ws = MagicMock()
        mock_sh.add_worksheet.return_value = mock_new_ws

        await client.ensure_sheet("sheet_123", "Потенциальные", ["Col1", "Col2"])

        mock_sh.add_worksheet.assert_called_once()
        assert mock_sh.add_worksheet.call_args.kwargs["title"] == "Потенциальные"
        mock_new_ws.append_row.assert_called_once()
        mock_new_ws.freeze.assert_called_once_with(rows=1)

    async def test_ensure_sheet_skips_when_exists(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_ws_results = MagicMock()
        mock_ws_results.title = "Результаты"
        mock_ws_potential = MagicMock()
        mock_ws_potential.title = "Потенциальные"
        mock_sh.worksheets.return_value = [mock_ws_results, mock_ws_potential]

        await client.ensure_sheet("sheet_123", "Потенциальные", ["Col1", "Col2"])

        mock_sh.add_worksheet.assert_not_called()

    async def test_append_to_sheet_by_title(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_ws = MagicMock()
        mock_sh.worksheet.return_value = mock_ws

        await client.append_to_sheet("sheet_123", "Потенциальные", ["a", "b"])

        mock_sh.worksheet.assert_called_once_with("Потенциальные")
        mock_ws.append_row.assert_called_once()


class TestAppendRowMigration:
    async def test_migrates_sheet1_russian(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """append_row renames default sheet to expected_title and resizes."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_sh.sheet1.title = "Лист1"

        await client.append_row(
            "sheet_123",
            ["a", "b"],
            expected_title="Результаты",
            expected_cols=15,
        )

        mock_sh.sheet1.update_title.assert_called_once_with("Результаты")
        mock_sh.sheet1.resize.assert_called_once_with(cols=15)
        mock_sh.sheet1.append_row.assert_called_once()

    async def test_migrates_sheet1_english(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """append_row renames 'Sheet1' to expected_title and resizes."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_sh.sheet1.title = "Sheet1"

        await client.append_row(
            "sheet_123",
            ["a", "b"],
            expected_title="Результаты",
            expected_cols=15,
        )

        mock_sh.sheet1.update_title.assert_called_once_with("Результаты")
        mock_sh.sheet1.resize.assert_called_once_with(cols=15)

    async def test_no_migration_without_expected_title(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """append_row without expected_title does NOT rename (backward compat)."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_sh.sheet1.title = "Лист1"

        await client.append_row("sheet_123", ["a", "b"])

        mock_sh.sheet1.update_title.assert_not_called()
        mock_sh.sheet1.resize.assert_not_called()
        mock_sh.sheet1.append_row.assert_called_once()

    async def test_no_migration_when_title_already_correct(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """append_row with already-correct title does NOT rename."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_sh.sheet1.title = "Результаты"

        await client.append_row(
            "sheet_123",
            ["a", "b"],
            expected_title="Результаты",
            expected_cols=15,
        )

        mock_sh.sheet1.update_title.assert_not_called()
        mock_sh.sheet1.resize.assert_not_called()
        mock_sh.sheet1.append_row.assert_called_once()

    async def test_migration_without_expected_cols_skips_resize(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """append_row with expected_title but no cols renames, skips resize."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_sh.sheet1.title = "Sheet1"

        await client.append_row(
            "sheet_123",
            ["a", "b"],
            expected_title="Результаты",
        )

        mock_sh.sheet1.update_title.assert_called_once_with("Результаты")
        mock_sh.sheet1.resize.assert_not_called()
        mock_sh.sheet1.append_row.assert_called_once()


class TestFilterView:
    async def test_create_filter_view_calls_batch_update(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_sh.sheet1.id = 0
        mock_sh.batch_update.return_value = {
            "replies": [{"addFilterView": {"filter": {"filterViewId": 123}}}],
        }
        mock_gc.open_by_key.return_value = mock_sh

        view_id = await client.create_filter_view("sid123", date="14.04.2026")

        assert view_id == 123
        mock_sh.batch_update.assert_called_once()
        body = mock_sh.batch_update.call_args[0][0]
        req = body["requests"][0]["addFilterView"]
        assert req["filter"]["title"]
        assert "14.04.2026" in str(req["filter"]["criteria"])

    async def test_update_filter_view_date(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh

        await client.update_filter_view_date(
            "sid123",
            filter_view_id=123,
            date="15.04.2026",
        )

        mock_sh.batch_update.assert_called_once()
        body = mock_sh.batch_update.call_args[0][0]
        req = body["requests"][0]["updateFilterView"]
        assert req["filter"]["filterViewId"] == 123
        assert "15.04.2026" in str(req["filter"]["criteria"])
