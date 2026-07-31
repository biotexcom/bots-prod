"""Tests for repository protocol compliance."""

from unittest.mock import AsyncMock

from libs.repositories.protocols import (
    ContactArchiveWriter,
    ContactByIdReader,
    ContactInProgramWriter,
    ContactPhoneReader,
    ContactReturnToQueueWriter,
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


class TestContactProtocols:
    def test_contact_by_id_reader_is_runtime_checkable(self) -> None:
        mock = AsyncMock()
        mock.get_by_id = AsyncMock(return_value=None)
        assert isinstance(mock, ContactByIdReader)

    def test_contact_phone_reader_is_runtime_checkable(self) -> None:
        mock = AsyncMock()
        mock.get_by_contact_id = AsyncMock(return_value=[])
        assert isinstance(mock, ContactPhoneReader)

    def test_contact_archive_writer_is_runtime_checkable(self) -> None:
        mock = AsyncMock()
        mock.mark_archived_on_conn = AsyncMock()
        mock.move_to_trash_on_conn = AsyncMock()
        assert isinstance(mock, ContactArchiveWriter)

    def test_contact_return_to_queue_writer_is_runtime_checkable(self) -> None:
        mock = AsyncMock()
        mock.return_to_queue_fields_on_conn = AsyncMock()
        # The row lock the finalization guard needs is part of the contract.
        mock.lock_contact_on_conn = AsyncMock()
        assert isinstance(mock, ContactReturnToQueueWriter)

    def test_contact_in_program_writer_is_runtime_checkable(self) -> None:
        mock = AsyncMock()
        mock.mark_in_program_on_conn = AsyncMock()
        # The row lock the finalization guard needs is part of the contract.
        mock.lock_contact_on_conn = AsyncMock()
        assert isinstance(mock, ContactInProgramWriter)
