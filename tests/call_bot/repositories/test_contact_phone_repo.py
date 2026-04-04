"""Tests for ContactPhoneRepository (real Supabase)."""

import pytest
import pytest_asyncio

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from supabase import AsyncClient
from tests.conftest import create_test_contact

pytestmark = pytest.mark.xdist_group("db")


@pytest_asyncio.fixture
async def repo(supabase: AsyncClient) -> ContactPhoneRepository:
    return ContactPhoneRepository(supabase)


class TestGetByContactId:
    async def test_returns_empty_for_no_phones(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000001")
        # Delete auto-migrated phone
        from call_bot.common.constants import DB_SCHEMA
        await supabase.schema(DB_SCHEMA).table("contact_phones").delete().eq(
            "contact_id", contact.id
        ).execute()

        phones = await repo.get_by_contact_id(contact.id)
        assert phones == []

    async def test_returns_phones_sorted_primary_first(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000002")
        from call_bot.common.constants import DB_SCHEMA
        # Delete auto-migrated, insert manually
        await supabase.schema(DB_SCHEMA).table("contact_phones").delete().eq(
            "contact_id", contact.id
        ).execute()
        await supabase.schema(DB_SCHEMA).table("contact_phones").insert([
            {
                "contact_id": contact.id, "phone": "+998900000003",
                "country_code": "UZ", "is_primary": False,
            },
            {
                "contact_id": contact.id, "phone": "+998900000002",
                "country_code": "UZ", "is_primary": True,
            },
        ]).execute()

        phones = await repo.get_by_contact_id(contact.id)
        assert len(phones) == 2
        assert phones[0].is_primary is True
        assert phones[0].phone == "+998900000002"


class TestReplacePhones:
    async def test_replaces_all_phones(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000010")
        new_phones = [
            {"phone": "+998900000011", "country_code": "UZ", "is_primary": True},
            {
                "phone": "+79001234567", "country_code": "RU",
                "is_primary": False, "has_whatsapp": True,
            },
        ]
        result = await repo.replace_phones(contact.id, new_phones)
        assert len(result) == 2

        # Verify old phone is gone
        phones = await repo.get_by_contact_id(contact.id)
        phone_numbers = {p.phone for p in phones}
        assert "+998900000010" not in phone_numbers
        assert "+998900000011" in phone_numbers
        assert "+79001234567" in phone_numbers

    async def test_replace_with_telegram_username(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000020")
        new_phones = [
            {
                "phone": "+998900000021",
                "country_code": "UZ",
                "is_primary": True,
                "has_telegram": True,
                "telegram_username": "testuser",
            },
        ]
        result = await repo.replace_phones(contact.id, new_phones)
        assert result[0].has_telegram is True
        assert result[0].telegram_username == "testuser"
