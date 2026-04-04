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
    async def assign_batch(
        self, telegram_id: int, count: int, after_id: int = 0
    ) -> list[Contact]:
        """Atomically assign N free contacts via RPC. FOR UPDATE SKIP LOCKED."""
        response = (
            await self._client.schema(DB_SCHEMA)
            .rpc(
                "assign_batch",
                {
                    "p_telegram_id": telegram_id,
                    "p_count": count,
                    "p_after_id": after_id,
                },
            )
            .execute()
        )
        logger.info(
            "batch_assigned",
            telegram_id=telegram_id,
            count=len(response.data),
            after_id=after_id,
        )
        return [Contact.model_validate(row) for row in response.data]

    @_RETRY
    async def mark_called(
        self, contact_id: int, last_call_status: str, *, cause: int | None = None
    ) -> None:
        """Mark single contact as called."""
        data: dict[str, object] = {
            "status": "called",
            "last_call_status": last_call_status,
            "last_call_cause": cause,
        }
        await self._table().update(data).eq("id", contact_id).execute()
        logger.debug(
            "contact_marked_called",
            contact_id=contact_id,
            status=last_call_status,
            cause=cause,
        )

    @_RETRY
    async def mark_called_batch(
        self, updates: list[tuple[int, str, int | None]]
    ) -> None:
        """Mark multiple contacts as called via single RPC call."""
        if not updates:
            return
        ids = [cid for cid, _, _ in updates]
        statuses = [status for _, status, _ in updates]
        causes = [cause for _, _, cause in updates]
        await (
            self._client.schema(DB_SCHEMA)
            .rpc(
                "mark_called_batch",
                {"p_ids": ids, "p_statuses": statuses, "p_causes": causes},
            )
            .execute()
        )
        logger.debug("contacts_marked_called_batch", count=len(updates))

    @_RETRY
    async def get_assigned_ids(self, telegram_id: int) -> list[int]:
        """Get IDs of contacts currently assigned to a trainee."""
        response = (
            await self._table()
            .select("id")
            .eq("assigned_to", telegram_id)
            .eq("status", "assigned")
            .order("id")
            .execute()
        )
        return [row["id"] for row in response.data]

    @_RETRY
    async def get_assigned_contacts(self, telegram_id: int) -> list[Contact]:
        """Get all contacts currently assigned to a trainee."""
        response = await (
            self._table()
            .select("*")
            .eq("assigned_to", telegram_id)
            .eq("status", "assigned")
            .order("id")
            .execute()
        )
        logger.debug(
            "assigned_contacts_fetched",
            telegram_id=telegram_id,
            count=len(response.data),
        )
        return [Contact.model_validate(row) for row in response.data]

    @_RETRY
    async def release_assigned(self, telegram_id: int) -> int:
        """Release all assigned contacts back to 'new'. Returns count released."""
        response = (
            await self._table()
            .update({"status": "new", "assigned_to": None, "assigned_at": None})
            .eq("assigned_to", telegram_id)
            .eq("status", "assigned")
            .execute()
        )
        count = len(response.data)
        logger.info("contacts_released", telegram_id=telegram_id, count=count)
        return count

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
    async def apply_disposition(
        self,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int:
        """Apply disposition via RPC. Returns new noanswer_streak value."""
        response = (
            await self._client.schema(DB_SCHEMA)
            .rpc(
                "apply_disposition",
                {
                    "p_contact_id": contact_id,
                    "p_status": status,
                    "p_disposition": disposition,
                    "p_disposition_by": disposition_by,
                    "p_increment_streak": increment_streak,
                    "p_reset_streak": reset_streak,
                },
            )
            .execute()
        )
        streak = response.data if isinstance(response.data, int) else 0
        logger.info(
            "disposition_applied",
            contact_id=contact_id,
            status=status,
            disposition=disposition,
            streak=streak,
        )
        return streak

    @_RETRY
    async def move_to_trash(
        self,
        contact_id: int,
        *,
        trash_reason: str,
        trashed_by: int,
    ) -> None:
        """Move contact to trash via atomic RPC."""
        await (
            self._client.schema(DB_SCHEMA)
            .rpc(
                "move_to_trash",
                {
                    "p_contact_id": contact_id,
                    "p_reason": trash_reason,
                    "p_by": trashed_by,
                },
            )
            .execute()
        )
        logger.info(
            "contact_trashed",
            contact_id=contact_id,
            reason=trash_reason,
        )

    @_RETRY
    async def update_fields(self, contact_id: int, fields: dict[str, object]) -> None:
        """Update specific fields on a contact. Used by webapp form."""
        await self._table().update(fields).eq("id", contact_id).execute()
        logger.debug("contact_fields_updated", contact_id=contact_id, fields=list(fields.keys()))

    @_RETRY
    async def delete_all(self) -> None:
        """Delete all contacts. Used by DevLoadService on shutdown."""
        await self._table().delete().neq("id", 0).execute()
        logger.debug("contacts_deleted_all")
