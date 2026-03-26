"""Girl repository — data access for visa_bot.girls."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog

from supabase import AsyncClient
from visa_bot.common.constants import DB_SCHEMA
from visa_bot.errors import GirlNotFoundError
from visa_bot.models.girl import Girl

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class GirlRepository:
    """Supabase wrapper for visa_bot.girls table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("girls")

    @_RETRY
    async def get_by_id(self, girl_id: UUID) -> Girl:
        """Get girl by ID. Raises GirlNotFoundError if not found."""
        response = await self._table().select("*").eq("id", str(girl_id)).execute()
        if not response.data:
            raise GirlNotFoundError(girl_id=girl_id)
        logger.debug("girl_fetched", girl_id=str(girl_id))
        return Girl.model_validate(response.data[0])

    @_RETRY
    async def get_all_active(self) -> list[Girl]:
        """Get all girls with status='active'."""
        response = (
            await self._table()
            .select("*")
            .eq("status", "active")
            .order("created_at")
            .execute()
        )
        logger.debug("girls_active_fetched", count=len(response.data))
        return [Girl.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Girl:
        """Create a new girl record."""
        response = await self._table().insert(fields).execute()
        logger.info("girl_created", girl_id=response.data[0]["id"])
        return Girl.model_validate(response.data[0])

    @_RETRY
    async def update(self, girl_id: UUID, **fields: Any) -> Girl:
        """Update girl fields. Returns updated girl."""
        response = (
            await self._table()
            .update(fields)
            .eq("id", str(girl_id))
            .execute()
        )
        if not response.data:
            raise GirlNotFoundError(girl_id=girl_id)
        logger.info("girl_updated", girl_id=str(girl_id), fields=list(fields))
        return Girl.model_validate(response.data[0])
