"""Tests for ManagerProvider DI wiring."""

from unittest.mock import AsyncMock

from dishka import Provider

from call_bot.providers.manager import ManagerProvider
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.protocols import ManagerReader


class TestManagerProvider:
    def test_is_provider(self) -> None:
        assert issubclass(ManagerProvider, Provider)

    def test_manager_repo_returns_repository(self) -> None:
        provider = ManagerProvider()
        client = AsyncMock()
        result = provider.manager_repo(client)
        assert isinstance(result, ManagerRepository)

    def test_manager_repo_satisfies_reader_protocol(self) -> None:
        provider = ManagerProvider()
        client = AsyncMock()
        result = provider.manager_repo(client)
        assert isinstance(result, ManagerReader)
