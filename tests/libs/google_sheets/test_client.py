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
        mock_gspread.oauth.return_value = mock_gc
        return GoogleSheetsClient("/fake/creds.json", "/fake/auth.json")


class TestGoogleSheetsClient:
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
