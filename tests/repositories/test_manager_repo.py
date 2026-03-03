"""Integration tests for ManagerRepository against real test Supabase."""

import pytest
import pytest_asyncio

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)
from supabase import AsyncClient
from tests.conftest import create_test_manager

# ── fixtures ──────────────────────────────────────────────────


@pytest_asyncio.fixture
async def manager_repo(supabase: AsyncClient) -> ManagerRepository:
    return ManagerRepository(supabase)


# ── protocol compliance ──────────────────────────────────────


class TestManagerRepoProtocol:
    def test_implements_auth_checker(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerAuthChecker)

    def test_implements_role_reader(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerRoleReader)

    def test_implements_list_reader(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerListReader)

    def test_implements_active_writer(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerActiveWriter)


# ── get_by_telegram_id ───────────────────────────────────────


@pytest.mark.asyncio
class TestGetByTelegramId:
    async def test_found(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(supabase, telegram_id=999000111)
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
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(supabase, telegram_id=999000222, role="owner")
        result = await manager_repo.get_by_telegram_id(999000222)
        assert result is not None
        assert result.role is ManagerRole.OWNER

    async def test_returns_sip_line(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(supabase, telegram_id=999000444, sip_line="10001")
        result = await manager_repo.get_by_telegram_id(999000444)
        assert result is not None
        assert result.sip_line == "10001"

    async def test_sip_line_defaults_to_none(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(supabase, telegram_id=999000555)
        result = await manager_repo.get_by_telegram_id(999000555)
        assert result is not None
        assert result.sip_line is None

    async def test_returns_real_name(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(
            supabase,
            telegram_id=999000333,
            name="Display",
            real_name="Real Name",
        )
        result = await manager_repo.get_by_telegram_id(999000333)
        assert result is not None
        assert result.name == "Display"
        assert result.real_name == "Real Name"


# ── get_active_by_role ───────────────────────────────────────


@pytest.mark.asyncio
class TestGetActiveByRole:
    async def test_returns_active_managers(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(
            supabase, telegram_id=100, name="Active", role="manager"
        )
        await create_test_manager(
            supabase,
            telegram_id=200,
            name="Inactive",
            role="manager",
            is_active=False,
        )
        result = await manager_repo.get_active_by_role(ManagerRole.MANAGER)
        assert len(result) == 1
        assert result[0].telegram_id == 100

    async def test_filters_by_role(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(supabase, telegram_id=300, role="trainee")
        await create_test_manager(supabase, telegram_id=400, role="owner")
        managers = await manager_repo.get_active_by_role(ManagerRole.TRAINEE)
        tg_ids = [m.telegram_id for m in managers]
        assert 300 in tg_ids
        assert 400 not in tg_ids

    async def test_empty_result(self, manager_repo: ManagerRepository) -> None:
        result = await manager_repo.get_active_by_role(ManagerRole.ACCOUNTANT)
        assert result == []


# ── get_all ────────────────────────────────────────────────────


@pytest.mark.asyncio
class TestGetAll:
    async def test_returns_all_managers(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(supabase, telegram_id=100, name="A")
        await create_test_manager(supabase, telegram_id=200, name="B", is_active=False)
        result = await manager_repo.get_all()
        assert len(result) == 2

    async def test_active_first_ordering(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(
            supabase, telegram_id=100, name="Inactive", is_active=False
        )
        await create_test_manager(supabase, telegram_id=200, name="Active")
        result = await manager_repo.get_all()
        assert result[0].is_active is True
        assert result[1].is_active is False

    async def test_empty(self, manager_repo: ManagerRepository) -> None:
        result = await manager_repo.get_all()
        assert result == []


# ── get_by_id ──────────────────────────────────────────────────


@pytest.mark.asyncio
class TestGetById:
    async def test_found(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        created = await create_test_manager(supabase, telegram_id=100)
        result = await manager_repo.get_by_id(created.id)
        assert result is not None
        assert result.id == created.id
        assert result.telegram_id == 100

    async def test_not_found(self, manager_repo: ManagerRepository) -> None:
        result = await manager_repo.get_by_id(999999)
        assert result is None


# ── update_active ──────────────────────────────────────────────


@pytest.mark.asyncio
class TestUpdateActive:
    async def test_deactivate(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        created = await create_test_manager(supabase, telegram_id=100)
        result = await manager_repo.update_active(created.id, is_active=False)
        assert result.is_active is False
        assert result.id == created.id

    async def test_activate(
        self, manager_repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        created = await create_test_manager(supabase, telegram_id=200, is_active=False)
        result = await manager_repo.update_active(created.id, is_active=True)
        assert result.is_active is True
