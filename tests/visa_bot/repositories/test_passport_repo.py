"""Integration tests for PassportRepository."""

import pytest

from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl, create_test_passport
from visa_bot.models.passport import Passport
from visa_bot.repositories.passport_repo import PassportRepository
from visa_bot.repositories.protocols import (
    PassportCurrentReader,
    PassportListReader,
    PassportWriter,
)

pytestmark = pytest.mark.xdist_group("visa_bot_db")


@pytest.fixture
def repo(supabase: AsyncClient) -> PassportRepository:
    return PassportRepository(supabase)


class TestProtocols:
    def test_implements_current_reader(self, repo: PassportRepository) -> None:
        assert isinstance(repo, PassportCurrentReader)

    def test_implements_list_reader(self, repo: PassportRepository) -> None:
        assert isinstance(repo, PassportListReader)

    def test_implements_writer(self, repo: PassportRepository) -> None:
        assert isinstance(repo, PassportWriter)


class TestGetCurrent:
    async def test_returns_current_passport(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        result = await repo.get_current(girl.id)
        assert result is not None
        assert result.id == passport.id
        assert result.is_current is True

    async def test_returns_none_when_no_current(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id, is_current=False)
        result = await repo.get_current(girl.id)
        assert result is None

    async def test_returns_none_when_no_passports(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_current(girl.id)
        assert result is None


class TestGetAll:
    async def test_returns_all_passports(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id, passport_number="AA111")
        await create_test_passport(
            supabase,
            girl.id,
            passport_number="BB222",
            is_current=False,
        )
        result = await repo.get_all(girl.id)
        assert len(result) == 2


class TestCreate:
    async def test_creates_passport(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        p = await repo.create(
            girl_id=str(girl.id),
            passport_number="NEW999",
            full_name="NEW GIRL",
            valid_until="2032-01-01",
        )
        assert isinstance(p, Passport)
        assert p.passport_number == "NEW999"


class TestDeactivateAll:
    async def test_deactivates(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id)
        await repo.deactivate_all(girl.id)
        result = await repo.get_current(girl.id)
        assert result is None


class TestFindByNumber:
    async def test_finds_passport(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id, passport_number="UNIQUE1")
        result = await repo.find_by_number("UNIQUE1")
        assert result is not None
        assert result.passport_number == "UNIQUE1"

    async def test_returns_none_when_not_found(self, repo: PassportRepository) -> None:
        result = await repo.find_by_number("NONEXISTENT")
        assert result is None
