"""Integration tests for ContactPhoneRepository against local Postgres."""

import asyncpg
import pytest
import pytest_asyncio

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from call_bot.models.contact_phone import ContactPhone  # noqa: E402
from call_bot.repositories.contact_phone_repo import (  # noqa: E402
    ContactPhoneRepository,
)
from call_bot.repositories.protocols import (  # noqa: E402
    ContactPhoneBulkWriter,
    ContactPhoneChecker,
    ContactPhoneReader,
    ContactPhoneWriter,
)
from tests.conftest import create_test_contact_pg  # noqa: E402


@pytest_asyncio.fixture
async def phone_repo(test_pool: asyncpg.Pool) -> ContactPhoneRepository:
    return ContactPhoneRepository(test_pool)


class TestProtocols:
    def test_implements_reader(self, phone_repo: ContactPhoneRepository) -> None:
        assert isinstance(phone_repo, ContactPhoneReader)

    def test_implements_writer(self, phone_repo: ContactPhoneRepository) -> None:
        assert isinstance(phone_repo, ContactPhoneWriter)

    def test_implements_checker(self, phone_repo: ContactPhoneRepository) -> None:
        assert isinstance(phone_repo, ContactPhoneChecker)

    def test_implements_bulk_writer(self, phone_repo: ContactPhoneRepository) -> None:
        assert isinstance(phone_repo, ContactPhoneBulkWriter)


class TestGetByContactId:
    async def test_returns_empty(
        self, phone_repo: ContactPhoneRepository, test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        result = await phone_repo.get_by_contact_id(contact.id)
        assert result == []

    async def test_returns_phones(
        self, phone_repo: ContactPhoneRepository, test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            """INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)
               VALUES ($1, $2, true), ($1, $3, false)""",
            contact.id, "+998900001111", "+998900002222",
        )
        result = await phone_repo.get_by_contact_id(contact.id)
        assert len(result) == 2
        assert all(isinstance(p, ContactPhone) for p in result)
        assert result[0].is_primary is True


class TestReplacePhones:
    async def test_replaces_and_returns(
        self, phone_repo: ContactPhoneRepository, test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        phones = [
            {"phone": "+998900001111", "is_primary": True},
            {"phone": "+998900002222", "is_primary": False},
        ]
        result = await phone_repo.replace_phones(contact.id, phones)
        assert len(result) == 2
        assert result[0].phone == "+998900001111"


class TestGetExistingPhones:
    async def test_finds_existing(
        self, phone_repo: ContactPhoneRepository, test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            contact.id, "+998900001111",
        )
        result = await phone_repo.get_existing_phones(
            ["+998900001111", "+998900009999"],
        )
        assert result == {"+998900001111"}

    async def test_empty_input(self, phone_repo: ContactPhoneRepository) -> None:
        assert await phone_repo.get_existing_phones([]) == set()


class TestBulkInsertPhones:
    async def test_inserts_multiple(
        self, phone_repo: ContactPhoneRepository, test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        rows = [
            {"contact_id": contact.id, "phone": "+998900001111", "is_primary": True},
            {"contact_id": contact.id, "phone": "+998900002222"},
        ]
        count = await phone_repo.bulk_insert_phones(rows)
        assert count == 2

    async def test_empty_noop(self, phone_repo: ContactPhoneRepository) -> None:
        assert await phone_repo.bulk_insert_phones([]) == 0
