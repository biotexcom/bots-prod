"""Tests for ManagerProvider DI wiring."""

from unittest.mock import AsyncMock

import asyncpg
from dishka import Provider

from call_bot.providers.manager import ManagerProvider
from call_bot.repositories.manager_repo import ManagerRepository
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)


class TestManagerProvider:
    def test_is_provider(self) -> None:
        assert issubclass(ManagerProvider, Provider)

    def test_manager_repo_returns_repository(self) -> None:
        provider = ManagerProvider()
        pool = AsyncMock(spec=asyncpg.Pool)
        result = provider.manager_repo(pool)
        assert isinstance(result, ManagerRepository)

    def test_manager_repo_satisfies_auth_checker(self) -> None:
        provider = ManagerProvider()
        pool = AsyncMock(spec=asyncpg.Pool)
        result = provider.manager_repo(pool)
        assert isinstance(result, ManagerAuthChecker)

    def test_manager_repo_satisfies_role_reader(self) -> None:
        provider = ManagerProvider()
        pool = AsyncMock(spec=asyncpg.Pool)
        result = provider.manager_repo(pool)
        assert isinstance(result, ManagerRoleReader)

    def test_manager_repo_satisfies_list_reader(self) -> None:
        provider = ManagerProvider()
        pool = AsyncMock(spec=asyncpg.Pool)
        result = provider.manager_repo(pool)
        assert isinstance(result, ManagerListReader)

    def test_manager_repo_satisfies_active_writer(self) -> None:
        provider = ManagerProvider()
        pool = AsyncMock(spec=asyncpg.Pool)
        result = provider.manager_repo(pool)
        assert isinstance(result, ManagerActiveWriter)
