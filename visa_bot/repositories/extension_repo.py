"""Extension repository — data access for visa_bot.extensions."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog

from supabase import AsyncClient
from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.extension import Extension

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ExtensionRepository:
    """Supabase wrapper for visa_bot.extensions table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("extensions")

    @_RETRY
    async def get_all(self, girl_id: UUID) -> list[Extension]:
        """Get all extensions for a girl, ordered by created_at."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("created_at")
            .execute()
        )
        return [Extension.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Extension:
        """Create a new extension record."""
        response = await self._table().insert(fields).execute()
        logger.info("extension_created", extension_id=response.data[0]["id"])
        return Extension.model_validate(response.data[0])
