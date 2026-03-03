"""Integration tests for ContactRepository against real test Supabase."""

import pytest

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
class TestGetBatch:
    async def test_returns_up_to_count(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        for i in range(3):
            await create_test_contact(supabase, phone=f"+7900200000{i}")
        batch = await repo.get_batch(2)
        assert len(batch) == 2
        assert all(isinstance(c, Contact) for c in batch)

    async def test_returns_ordered_by_id(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        for i in range(3):
            await create_test_contact(supabase, phone=f"+7900300000{i}")
        batch = await repo.get_batch(3)
        ids = [c.id for c in batch]
        assert ids == sorted(ids)

    async def test_empty_table_returns_empty_list(
        self,
        repo: ContactRepository,
    ) -> None:
        batch = await repo.get_batch(10)
        assert batch == []

    async def test_get_batch_skips_called_contacts(
        self,
        repo: ContactRepository,
        supabase: AsyncClient,
    ) -> None:
        """get_batch only returns contacts with status='new'."""
        c1 = await create_test_contact(supabase, phone="+79001111111")
        c2 = await create_test_contact(supabase, phone="+79002222222")
        # Mark c1 as called
        from call_bot.common.constants import DB_SCHEMA

        await (
            supabase.schema(DB_SCHEMA)
            .table("contacts")
            .update({"status": "called"})
            .eq("id", c1.id)
            .execute()
        )

        batch = await repo.get_batch(10)
        ids = [c.id for c in batch]
        assert c1.id not in ids
        assert c2.id in ids


@pytest.mark.asyncio
class TestGetByPhone:
    async def test_found(self, repo: ContactRepository, supabase: AsyncClient) -> None:
        raw = await create_test_contact(supabase, phone="+79004444444")
        contact = await repo.get_by_phone("+79004444444")
        assert contact is not None
        assert contact.id == raw.id
        assert contact.phone == "+79004444444"

    async def test_not_found_returns_none(
        self,
        repo: ContactRepository,
    ) -> None:
        result = await repo.get_by_phone("+70000000000")
        assert result is None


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
        found = await repo.get_by_phone("+79007777771")
        assert found is not None
        assert found.name == "Readable"


@pytest.mark.asyncio
class TestUpdate:
    async def test_updates_fields(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_contact(supabase, phone="+79006666666", name="Old")
        updated = await repo.update(raw.id, {"name": "New", "age": 30})
        assert updated.name == "New"
        assert updated.age == 30
        assert updated.id == raw.id

    async def test_preserves_unchanged_fields(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_contact(
            supabase, phone="+79008888888", name="Keep", city="SPb"
        )
        updated = await repo.update(raw.id, {"name": "Changed"})
        assert updated.name == "Changed"
        assert updated.city == "SPb"

    async def test_not_found_raises(self, repo: ContactRepository) -> None:
        with pytest.raises(ContactNotFoundError) as exc_info:
            await repo.update(999999, {"name": "Ghost"})
        assert exc_info.value.contact_id == 999999
