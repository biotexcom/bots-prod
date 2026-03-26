"""Passport repository — data access for visa_bot.passports."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.passport import Passport

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class PassportRepository:
    """Supabase wrapper for visa_bot.passports table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("passports")

    @_RETRY
    async def get_current(self, girl_id: UUID) -> Passport | None:
        """Get current passport (is_current=true). Returns None if no current."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .eq("is_current", True)
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Passport.model_validate(response.data[0])

    @_RETRY
    async def get_all(self, girl_id: UUID) -> list[Passport]:
        """Get all passports for a girl, ordered by created_at desc."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("created_at", desc=True)
            .execute()
        )
        return [Passport.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Passport:
        """Create a new passport record."""
        response = await self._table().insert(fields).execute()
        logger.info("passport_created", passport_id=response.data[0]["id"])
        return Passport.model_validate(response.data[0])

    @_RETRY
    async def deactivate_all(self, girl_id: UUID) -> None:
        """Set is_current=false on all passports for a girl."""
        await (
            self._table()
            .update({"is_current": False})
            .eq("girl_id", str(girl_id))
            .execute()
        )
        logger.info("passports_deactivated", girl_id=str(girl_id))

    @_RETRY
    async def find_by_number(self, passport_number: str) -> Passport | None:
        """Find passport by number. Returns None if not found."""
        response = (
            await self._table()
            .select("*")
            .eq("passport_number", passport_number)
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Passport.model_validate(response.data[0])
