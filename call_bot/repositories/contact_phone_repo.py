"""ContactPhone repository — data access for call_bot.contact_phones."""

from __future__ import annotations

import httpx
import stamina
import structlog

from call_bot.common.constants import DB_SCHEMA
from call_bot.models.contact_phone import ContactPhone
from supabase import AsyncClient

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ContactPhoneRepository:
    """Thin Supabase wrapper for contact_phones table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self):  # noqa: ANN202
        return self._client.schema(DB_SCHEMA).table("contact_phones")

    @_RETRY
    async def get_by_contact_id(self, contact_id: int) -> list[ContactPhone]:
        """Get all phones for a contact, primary first."""
        response = (
            await self._table()
            .select("*")
            .eq("contact_id", contact_id)
            .order("is_primary", desc=True)
            .order("id")
            .execute()
        )
        logger.debug("phones_fetched", contact_id=contact_id, count=len(response.data))
        return [ContactPhone.model_validate(row) for row in response.data]

    @_RETRY
    async def replace_phones(
        self, contact_id: int, phones: list[dict[str, object]]
    ) -> list[ContactPhone]:
        """Atomically replace all phones for a contact via RPC."""
        response = (
            await self._client.schema(DB_SCHEMA)
            .rpc(
                "replace_contact_phones",
                {
                    "p_contact_id": contact_id,
                    "p_phones": phones,
                },
            )
            .execute()
        )
        logger.info(
            "phones_replaced",
            contact_id=contact_id,
            count=len(response.data),
        )
        return [ContactPhone.model_validate(row) for row in response.data]
