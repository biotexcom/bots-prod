"""Integration tests for ManagerRepository against local Postgres (asyncpg)."""

import asyncpg
import pytest
import pytest_asyncio

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from apps.call_bot.repositories.manager_repo import ManagerRepository  # noqa: E402
from libs.models.enums import ManagerRole  # noqa: E402
from libs.models.manager import Manager  # noqa: E402
from libs.repositories.protocols import (  # noqa: E402
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)
from tests.conftest import create_test_manager_pg  # noqa: E402


@pytest_asyncio.fixture
async def manager_repo(test_pool: asyncpg.Pool) -> ManagerRepository:
    return ManagerRepository(test_pool)


class TestManagerRepoProtocol:
    def test_implements_auth_checker(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerAuthChecker)

    def test_implements_role_reader(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerRoleReader)

    def test_implements_list_reader(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerListReader)


class TestGetByTelegramId:
    async def test_found(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_manager_pg(test_pool, telegram_id=999000111)
        result = await manager_repo.get_by_telegram_id(999000111)
        assert result is not None
        assert isinstance(result, Manager)
        assert result.telegram_id == 999000111

    async def test_not_found_returns_none(
        self, manager_repo: ManagerRepository
    ) -> None:
        result = await manager_repo.get_by_telegram_id(000000000)
        assert result is None

    async def test_returns_correct_role(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_manager_pg(test_pool, telegram_id=999000222, role="owner")
        result = await manager_repo.get_by_telegram_id(999000222)
        assert result is not None
        assert result.role is ManagerRole.OWNER

    async def test_returns_pseudonym(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_manager_pg(
            test_pool,
            telegram_id=999000333,
            pseudonym="Display",
            real_name="Real Name",
        )
        result = await manager_repo.get_by_telegram_id(999000333)
        assert result is not None
        assert result.pseudonym == "Display"
        assert result.real_name == "Real Name"


class TestGetActiveByRole:
    async def test_returns_active_managers(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_manager_pg(
            test_pool,
            telegram_id=100,
            pseudonym="Active",
            role="manager",
        )
        await create_test_manager_pg(
            test_pool,
            telegram_id=200,
            pseudonym="Inactive",
            role="manager",
            is_active=False,
        )
        result = await manager_repo.get_active_by_role(ManagerRole.MANAGER)
        assert len(result) == 1
        assert result[0].telegram_id == 100

    async def test_filters_by_role(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_manager_pg(test_pool, telegram_id=300, role="trainee")
        await create_test_manager_pg(test_pool, telegram_id=400, role="owner")
        managers = await manager_repo.get_active_by_role(ManagerRole.TRAINEE)
        tg_ids = [m.telegram_id for m in managers]
        assert 300 in tg_ids
        assert 400 not in tg_ids

    async def test_empty_result(self, manager_repo: ManagerRepository) -> None:
        result = await manager_repo.get_active_by_role(ManagerRole.ACCOUNTANT)
        assert result == []


class TestGetAll:
    async def test_returns_all(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_manager_pg(test_pool, telegram_id=100, pseudonym="A")
        await create_test_manager_pg(
            test_pool,
            telegram_id=200,
            pseudonym="B",
            is_active=False,
        )
        result = await manager_repo.get_all()
        assert len(result) == 2

    async def test_active_first_ordering(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_manager_pg(
            test_pool,
            telegram_id=100,
            pseudonym="Inactive",
            is_active=False,
        )
        await create_test_manager_pg(test_pool, telegram_id=200, pseudonym="Active")
        result = await manager_repo.get_all()
        assert result[0].is_active is True
        assert result[1].is_active is False

    async def test_empty(self, manager_repo: ManagerRepository) -> None:
        result = await manager_repo.get_all()
        assert result == []


class TestGetById:
    async def test_found(
        self, manager_repo: ManagerRepository, test_pool: asyncpg.Pool
    ) -> None:
        created = await create_test_manager_pg(test_pool, telegram_id=100)
        result = await manager_repo.get_by_id(created.id)
        assert result is not None
        assert result.id == created.id

    async def test_not_found(self, manager_repo: ManagerRepository) -> None:
        result = await manager_repo.get_by_id(999999)
        assert result is None
