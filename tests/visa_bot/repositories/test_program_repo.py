"""Integration tests for ProgramRepository."""

import pytest

from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl, create_test_program
from visa_bot.models.program import Program
from visa_bot.repositories.program_repo import ProgramRepository
from visa_bot.repositories.protocols import ProgramReader, ProgramWriter

pytestmark = pytest.mark.xdist_group("visa_bot_db")


@pytest.fixture
def repo(supabase: AsyncClient) -> ProgramRepository:
    return ProgramRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: ProgramRepository) -> None:
        assert isinstance(repo, ProgramReader)

    def test_implements_writer(self, repo: ProgramRepository) -> None:
        assert isinstance(repo, ProgramWriter)


class TestGetActive:
    async def test_returns_active(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        result = await repo.get_active(girl.id)
        assert result is not None
        assert result.id == prog.id

    async def test_returns_none_when_no_active(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_program(supabase, girl.id, status="born")
        result = await repo.get_active(girl.id)
        assert result is None


class TestCreate:
    async def test_creates_program(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await repo.create(girl_id=str(girl.id))
        assert isinstance(prog, Program)
        assert prog.program_number == 1


class TestUpdate:
    async def test_updates_fields(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        updated = await repo.update(prog.id, pregnancy_days=120)
        assert updated.pregnancy_days == 120
