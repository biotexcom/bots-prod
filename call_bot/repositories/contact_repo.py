"""Contact repository -- data access layer for call_bot.contacts."""

from typing import Any

import httpx
import stamina

from call_bot.common.constants import DB_SCHEMA
from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact
from supabase import AsyncClient

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ContactRepository:
    """Thin Supabase wrapper for contacts table.

    All queries use the call_bot schema. Returns Contact models.
    """

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        """Get contacts table builder with schema set."""
        return self._client.schema(DB_SCHEMA).table("contacts")

    @_RETRY
    async def get_by_id(self, contact_id: int) -> Contact:
        """Get a single contact by ID.

        Raises ContactNotFoundError if not found.
        """
        response = await self._table().select("*").eq("id", contact_id).execute()
        if not response.data:
            raise ContactNotFoundError(contact_id=contact_id)
        return Contact.model_validate(response.data[0])

    @_RETRY
    async def get_batch_after(self, after_id: int, count: int) -> list[Contact]:
        """Cursor-based batch: contacts with id > after_id, ordered by id."""
        response = (
            await self._table()
            .select("*")
            .gt("id", after_id)
            .order("id")
            .limit(count)
            .execute()
        )
        return [Contact.model_validate(row) for row in response.data]

    @_RETRY
    async def count_all(self) -> int:
        """Count all contacts in the table."""
        response = await self._table().select("id", count="exact").execute()
        return response.count or 0

    @_RETRY
    async def get_id_at_offset(self, offset: int) -> int:
        """Get contact ID at given offset (for trainee spread). Returns 0 if empty."""
        response = (
            await self._table().select("id").order("id").range(offset, offset).execute()
        )
        if not response.data:
            return 0
        return int(response.data[0]["id"])

    @_RETRY
    async def get_existing_phones(self, phones: list[str]) -> set[str]:
        """Check which phones already exist in DB. Returns set of existing phones."""
        if not phones:
            return set()
        response = await self._table().select("phone").in_("phone", phones).execute()
        return {row["phone"] for row in response.data}

    @_RETRY
    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int:
        """Insert multiple contacts. Returns count of inserted rows."""
        if not rows:
            return 0
        response = await self._table().insert(rows).execute()
        return len(response.data)

    @_RETRY
    async def delete_all(self) -> None:
        """Delete all contacts. Used by DevLoadService on shutdown."""
        await self._table().delete().neq("id", 0).execute()
