"""Tests for ManagerReader protocol compliance."""

from unittest.mock import AsyncMock

from call_bot.services.protocols import ManagerReader


class TestManagerReaderProtocol:
    def test_async_mock_satisfies_protocol(self) -> None:
        mock = AsyncMock()
        mock.get_by_telegram_id = AsyncMock(return_value=None)
        mock.get_active_by_role = AsyncMock(return_value=[])
        assert isinstance(mock, ManagerReader)
