"""Tests for manager repository protocol compliance."""

from unittest.mock import AsyncMock

from call_bot.repositories.protocols import (
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)


class TestManagerProtocols:
    def test_async_mock_satisfies_auth_checker(self) -> None:
        mock = AsyncMock()
        mock.get_by_telegram_id = AsyncMock(return_value=None)
        assert isinstance(mock, ManagerAuthChecker)

    def test_async_mock_satisfies_role_reader(self) -> None:
        mock = AsyncMock()
        mock.get_active_by_role = AsyncMock(return_value=[])
        assert isinstance(mock, ManagerRoleReader)

    def test_async_mock_satisfies_list_reader(self) -> None:
        mock = AsyncMock()
        mock.get_all = AsyncMock(return_value=[])
        mock.get_by_id = AsyncMock(return_value=None)
        assert isinstance(mock, ManagerListReader)
