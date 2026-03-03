"""Integration tests for ManagerRepository against real test Supabase."""

import pytest
import pytest_asyncio

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.protocols import ManagerReader
from supabase import AsyncClient
from tests.conftest import create_test_manager

# ── fixtures ──────────────────────────────────────────────────


@pytest_asyncio.fixture
async def manager_repo(supabase: AsyncClient) -> ManagerRepository:
    return ManagerRepository(supabase)


# ── protocol compliance ──────────────────────────────────────


class TestManagerRepoProtocol:
    def test_implements_reader(self, manager_repo: ManagerRepository) -> None:
        assert isinstance(manager_repo, ManagerReader)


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
        await create_test_manager(supabase, telegram_id=300, role="manager")
        await create_test_manager(supabase, telegram_id=400, role="owner")
        managers = await manager_repo.get_active_by_role(ManagerRole.MANAGER)
        tg_ids = [m.telegram_id for m in managers]
        assert 300 in tg_ids
        assert 400 not in tg_ids

    async def test_empty_result(self, manager_repo: ManagerRepository) -> None:
        result = await manager_repo.get_active_by_role(ManagerRole.ACCOUNTANT)
        assert result == []
