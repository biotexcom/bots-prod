"""Contact repository -- data access layer for call_bot.contacts."""

from itertools import batched
from typing import Any

import httpx
import stamina
import structlog

from call_bot.common.constants import DB_SCHEMA
from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact
from supabase import AsyncClient

logger = structlog.get_logger(__name__)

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
        logger.debug("contact_fetched", contact_id=contact_id)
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
        logger.debug("batch_fetched", after_id=after_id, count=len(response.data))
        return [Contact.model_validate(row) for row in response.data]

    @_RETRY
    async def count_all(self) -> int:
        """Count all contacts in the table."""
        response = await self._table().select("id", count="exact").execute()
        count = response.count or 0
        logger.debug("contacts_counted", count=count)
        return count

    @_RETRY
    async def get_id_at_offset(self, offset: int) -> int:
        """Get contact ID at given offset (for trainee spread). Returns 0 if empty."""
        response = (
            await self._table().select("id").order("id").range(offset, offset).execute()
        )
        if not response.data:
            return 0
        logger.debug("contact_id_at_offset", offset=offset)
        return int(response.data[0]["id"])

    async def get_existing_phones(self, phones: list[str]) -> set[str]:
        """Check which phones already exist in DB. Returns set of existing phones."""
        if not phones:
            return set()
        result: set[str] = set()
        for chunk in batched(phones, 500):
            result |= await self._get_existing_phones_chunk(list(chunk))
        logger.debug("phones_checked", requested=len(phones), existing=len(result))
        return result

    @_RETRY
    async def _get_existing_phones_chunk(self, phones: list[str]) -> set[str]:
        response = await self._table().select("phone").in_("phone", phones).execute()
        return {row["phone"] for row in response.data}

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int:
        """Insert multiple contacts in batches. Returns count of inserted rows."""
        if not rows:
            return 0
        total = 0
        for chunk in batched(rows, 500):
            total += await self._insert_chunk(list(chunk))
        logger.debug("contacts_inserted", count=total)
        return total

    @_RETRY
    async def _insert_chunk(self, rows: list[dict[str, Any]]) -> int:
        response = await self._table().insert(rows).execute()
        return len(response.data)

    @_RETRY
    async def delete_all(self) -> None:
        """Delete all contacts. Used by DevLoadService on shutdown."""
        await self._table().delete().neq("id", 0).execute()
        logger.debug("contacts_deleted_all")
