"""Integration tests for ContactRepository against real test Supabase."""

import pytest

pytestmark = pytest.mark.xdist_group("db")

from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.protocols import (
    ContactBatchReader,
    ContactBulkWriter,
    ContactByIdReader,
    ContactPhoneChecker,
)
from supabase import AsyncClient
from tests.conftest import create_test_contact


class TestContactRepositoryProtocols:
    def test_implements_batch_reader(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactBatchReader)

    def test_implements_phone_checker(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactPhoneChecker)

    def test_implements_by_id_reader(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactByIdReader)

    def test_implements_bulk_writer(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactBulkWriter)


@pytest.mark.asyncio
class TestGetById:
    async def test_returns_contact(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_contact(supabase, phone="+79001111111")
        contact = await repo.get_by_id(raw.id)
        assert isinstance(contact, Contact)
        assert contact.phone == "+79001111111"
        assert contact.id == raw.id

    async def test_not_found_raises(self, repo: ContactRepository) -> None:
        with pytest.raises(ContactNotFoundError) as exc_info:
            await repo.get_by_id(999999)
        assert exc_info.value.contact_id == 999999


@pytest.mark.asyncio
class TestBulkInsert:
    async def test_inserts_multiple_rows(
        self,
        repo: ContactRepository,
    ) -> None:
        rows = [
            {"phone": "+79005555551", "name": "Anna"},
            {"phone": "+79005555552", "name": "Maria"},
            {"phone": "+79005555553"},
        ]
        count = await repo.bulk_insert(rows)
        assert count == 3

    async def test_returns_zero_for_empty_list(
        self,
        repo: ContactRepository,
    ) -> None:
        count = await repo.bulk_insert([])
        assert count == 0

    async def test_inserted_data_is_readable(
        self,
        repo: ContactRepository,
    ) -> None:
        rows = [{"phone": "+79007777771", "name": "Readable"}]
        await repo.bulk_insert(rows)
        existing = await repo.get_existing_phones(["+79007777771"])
        assert "+79007777771" in existing
