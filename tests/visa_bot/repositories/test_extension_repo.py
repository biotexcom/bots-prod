"""Integration tests for ExtensionRepository."""

from datetime import date

import pytest

from supabase import AsyncClient
from tests.visa_bot.conftest import (
    create_test_extension,
    create_test_girl,
    create_test_passport,
)
from visa_bot.models.extension import Extension
from visa_bot.repositories.extension_repo import ExtensionRepository
from visa_bot.repositories.protocols import ExtensionReader, ExtensionWriter

pytestmark = pytest.mark.xdist_group("visa_bot_db")


@pytest.fixture
def repo(supabase: AsyncClient) -> ExtensionRepository:
    return ExtensionRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: ExtensionRepository) -> None:
        assert isinstance(repo, ExtensionReader)

    def test_implements_writer(self, repo: ExtensionRepository) -> None:
        assert isinstance(repo, ExtensionWriter)


class TestGetAll:
    async def test_returns_all(
        self, repo: ExtensionRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        await create_test_extension(
            supabase,
            girl.id,
            passport.id,
            type_="dms_extension",
        )
        await create_test_extension(
            supabase,
            girl.id,
            passport.id,
            type_="deportation",
            end_date=date(2026, 7, 1),
        )
        result = await repo.get_all(girl.id)
        assert len(result) == 2

    async def test_empty(
        self,
        repo: ExtensionRepository,
        supabase: AsyncClient,
    ) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_all(girl.id)
        assert result == []


class TestCreate:
    async def test_creates_extension(
        self, repo: ExtensionRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        ext = await repo.create(
            girl_id=str(girl.id),
            passport_id=str(passport.id),
            country="ua",
            type="residence_permit",
            end_date="2027-01-01",
        )
        assert isinstance(ext, Extension)
