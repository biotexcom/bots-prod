"""Smoke test for database connectivity and schema setup."""

import pytest

pytestmark = pytest.mark.xdist_group("db")

from call_bot.common.constants import DB_SCHEMA
from call_bot.models.contact import Contact
from supabase import AsyncClient
from tests.conftest import create_test_contact, delete_all


@pytest.mark.asyncio
class TestDatabaseConnectivity:
    async def test_can_connect_to_test_db(self, supabase: AsyncClient) -> None:
        """Verify we can connect and query the call_bot schema."""
        response = await (
            supabase.schema(DB_SCHEMA).table("contacts").select("id").limit(1).execute()
        )
        assert response.data is not None

    async def test_create_and_read_contact(self, supabase: AsyncClient) -> None:
        """Verify CRUD works on call_bot.contacts."""
        try:
            contact = await create_test_contact(
                supabase, phone="+70000000001", name="Smoke Test"
            )
            assert isinstance(contact, Contact)
            assert contact.phone == "+70000000001"
            assert contact.name == "Smoke Test"
            assert contact.id is not None
        finally:
            await delete_all(supabase)

    async def test_cleanup_works(self, supabase: AsyncClient) -> None:
        """Verify delete_all cleans all contacts."""
        await create_test_contact(supabase, phone="+70000000002")
        await delete_all(supabase)

        response = await (
            supabase.schema(DB_SCHEMA).table("contacts").select("id").execute()
        )
        assert len(response.data) == 0
