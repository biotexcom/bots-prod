"""Integration tests for GirlRepository against real test Supabase."""

import pytest

from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl
from visa_bot.errors import GirlNotFoundError
from visa_bot.models.enums import Country, GirlStatus
from visa_bot.models.girl import Girl
from visa_bot.repositories.girl_repo import GirlRepository
from visa_bot.repositories.protocols import (
    GirlByIdReader,
    GirlListReader,
    GirlWriter,
)

pytestmark = pytest.mark.xdist_group("visa_bot_db")


@pytest.fixture
def repo(supabase: AsyncClient) -> GirlRepository:
    return GirlRepository(supabase)


class TestProtocols:
    def test_implements_by_id_reader(self, repo: GirlRepository) -> None:
        assert isinstance(repo, GirlByIdReader)

    def test_implements_list_reader(self, repo: GirlRepository) -> None:
        assert isinstance(repo, GirlListReader)

    def test_implements_writer(self, repo: GirlRepository) -> None:
        assert isinstance(repo, GirlWriter)


class TestGetById:
    async def test_returns_girl(
        self, repo: GirlRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_girl(supabase, first_name="Анна")
        girl = await repo.get_by_id(raw.id)
        assert isinstance(girl, Girl)
        assert girl.first_name == "Анна"

    async def test_not_found_raises(self, repo: GirlRepository) -> None:
        from uuid import uuid4

        with pytest.raises(GirlNotFoundError):
            await repo.get_by_id(uuid4())


class TestGetAllActive:
    async def test_returns_active_only(
        self, repo: GirlRepository, supabase: AsyncClient
    ) -> None:
        await create_test_girl(supabase, first_name="Active")
        await create_test_girl(supabase, first_name="Archived", status="archived")
        result = await repo.get_all_active()
        assert len(result) == 1
        assert result[0].first_name == "Active"

    async def test_empty(self, repo: GirlRepository) -> None:
        result = await repo.get_all_active()
        assert result == []


class TestCreate:
    async def test_creates_girl(self, repo: GirlRepository) -> None:
        girl = await repo.create(
            first_name="Новая",
            last_name="Девушка",
            date_of_birth="1998-01-15",
            current_country="md",
        )
        assert isinstance(girl, Girl)
        assert girl.first_name == "Новая"
        assert girl.current_country == Country.MD
        assert girl.status == GirlStatus.ACTIVE


class TestUpdate:
    async def test_updates_fields(
        self, repo: GirlRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_girl(supabase)
        updated = await repo.update(raw.id, status="paused", finish_reason="paused")
        assert updated.status == GirlStatus.PAUSED
