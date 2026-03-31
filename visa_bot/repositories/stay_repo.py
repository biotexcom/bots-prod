"""Stay repository — data access for visa_bot.stays."""

from datetime import date
from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog

from supabase import AsyncClient
from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.stay import Stay

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class StayRepository:
    """Supabase wrapper for visa_bot.stays table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("stays")

    @_RETRY
    async def get_by_girl(self, girl_id: UUID) -> list[Stay]:
        """Get all stays for a girl, ordered by entry_date."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("entry_date")
            .execute()
        )
        return [Stay.model_validate(row) for row in response.data]

    @_RETRY
    async def get_recent(self, girl_id: UUID, *, limit: int = 3) -> list[Stay]:
        """Get most recent stays, ordered by entry_date desc."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("entry_date", desc=True)
            .limit(limit)
            .execute()
        )
        return [Stay.model_validate(row) for row in reversed(response.data)]

    @_RETRY
    async def create(self, **fields: Any) -> Stay:
        """Create a new stay record."""
        response = await self._table().insert(fields).execute()
        logger.info("stay_created", stay_id=response.data[0]["id"])
        return Stay.model_validate(response.data[0])

    @_RETRY
    async def close(self, stay_id: UUID, exit_date: date) -> Stay:
        """Set exit_date on a stay (girl left the country)."""
        response = (
            await self._table()
            .update({"exit_date": exit_date.isoformat()})
            .eq("id", str(stay_id))
            .execute()
        )
        logger.info(
            "stay_closed",
            stay_id=str(stay_id),
            exit_date=exit_date.isoformat(),
        )
        return Stay.model_validate(response.data[0])
