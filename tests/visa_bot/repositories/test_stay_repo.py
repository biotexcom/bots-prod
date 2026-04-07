"""Integration tests for StayRepository."""

from datetime import date

import pytest

from supabase import AsyncClient
from tests.visa_bot.conftest import (
    create_test_girl,
    create_test_passport,
    create_test_stay,
)
from visa_bot.models.enums import Country
from visa_bot.models.stay import Stay
from visa_bot.repositories.protocols import StayListReader, StayWriter
from visa_bot.repositories.stay_repo import StayRepository

pytestmark = pytest.mark.xdist_group("visa_bot_db")


@pytest.fixture
def repo(supabase: AsyncClient) -> StayRepository:
    return StayRepository(supabase)


class TestProtocols:
    def test_implements_list_reader(self, repo: StayRepository) -> None:
        assert isinstance(repo, StayListReader)

    def test_implements_writer(self, repo: StayRepository) -> None:
        assert isinstance(repo, StayWriter)


class TestGetByGirl:
    async def test_returns_all_stays(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        await create_test_stay(
            supabase,
            girl.id,
            passport.id,
            entry_date=date(2026, 1, 1),
            exit_date=date(2026, 1, 10),
        )
        await create_test_stay(
            supabase,
            girl.id,
            passport.id,
            entry_date=date(2026, 2, 1),
        )
        result = await repo.get_by_girl(girl.id)
        assert len(result) == 2

    async def test_empty(self, repo: StayRepository, supabase: AsyncClient) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_by_girl(girl.id)
        assert result == []


class TestGetRecent:
    async def test_returns_limited(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        for i in range(5):
            await create_test_stay(
                supabase,
                girl.id,
                passport.id,
                entry_date=date(2026, 1 + i, 1),
                exit_date=date(2026, 1 + i, 10),
            )
        result = await repo.get_recent(girl.id, limit=3)
        assert len(result) == 3


class TestCreate:
    async def test_creates_stay(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        stay = await repo.create(
            girl_id=str(girl.id),
            passport_id=str(passport.id),
            country="ua",
            entry_date="2026-03-01",
        )
        assert isinstance(stay, Stay)
        assert stay.country == Country.UA


class TestClose:
    async def test_sets_exit_date(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        stay = await create_test_stay(supabase, girl.id, passport.id)
        closed = await repo.close(stay.id, date(2026, 3, 15))
        assert closed.exit_date == date(2026, 3, 15)
