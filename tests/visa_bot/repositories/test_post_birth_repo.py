"""Integration tests for PostBirthRepository."""

import pytest

from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl, create_test_program
from visa_bot.repositories.post_birth_repo import PostBirthRepository
from visa_bot.repositories.protocols import PostBirthReader, PostBirthWriter

pytestmark = pytest.mark.xdist_group("visa_bot_db")


@pytest.fixture
def repo(supabase: AsyncClient) -> PostBirthRepository:
    return PostBirthRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: PostBirthRepository) -> None:
        assert isinstance(repo, PostBirthReader)

    def test_implements_writer(self, repo: PostBirthRepository) -> None:
        assert isinstance(repo, PostBirthWriter)


class TestCreateAndRead:
    async def test_create_and_get_by_program(
        self, repo: PostBirthRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        pb = await repo.create(
            girl_id=str(girl.id),
            program_id=str(prog.id),
            birth_date="2026-08-15",
            cesarean=False,
            can_return=True,
        )
        result = await repo.get_by_program(prog.id)
        assert result is not None
        assert result.id == pb.id

    async def test_returns_none_when_no_record(
        self, repo: PostBirthRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        result = await repo.get_by_program(prog.id)
        assert result is None


class TestAddPhones:
    async def test_adds_phones(
        self, repo: PostBirthRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        pb = await repo.create(
            girl_id=str(girl.id),
            program_id=str(prog.id),
            birth_date="2026-08-15",
            cesarean=False,
            can_return=True,
        )
        phones = await repo.add_phones(pb.id, ["+380501111111", "+380502222222"])
        assert len(phones) == 2
        assert phones[0].phone == "+380501111111"
