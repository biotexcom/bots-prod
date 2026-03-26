"""Integration tests for BlacklistRepository."""

from datetime import date

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.models.blacklist import Blacklist
from visa_bot.repositories.blacklist_repo import BlacklistRepository
from visa_bot.repositories.protocols import BlacklistReader, BlacklistWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl


@pytest.fixture
def repo(supabase: AsyncClient) -> BlacklistRepository:
    return BlacklistRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: BlacklistRepository) -> None:
        assert isinstance(repo, BlacklistReader)

    def test_implements_writer(self, repo: BlacklistRepository) -> None:
        assert isinstance(repo, BlacklistWriter)


class TestGetActive:
    async def test_returns_active(
        self, repo: BlacklistRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await repo.create(girl.id, "Тестовая причина")
        result = await repo.get_active(girl.id)
        assert result is not None
        assert result.reason == "Тестовая причина"

    async def test_returns_none_when_not_blacklisted(
        self, repo: BlacklistRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_active(girl.id)
        assert result is None


class TestRemove:
    async def test_removes_from_blacklist(
        self, repo: BlacklistRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        bl = await repo.create(girl.id, "Причина")
        removed = await repo.remove(bl.id, "Ошибка", removed_at=date.today())
        assert removed.removed_at is not None
        assert removed.remove_reason == "Ошибка"
        # No longer active
        active = await repo.get_active(girl.id)
        assert active is None
