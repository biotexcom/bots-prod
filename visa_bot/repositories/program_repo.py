"""Program repository — data access for visa_bot.programs."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog

from supabase import AsyncClient
from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.program import Program

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ProgramRepository:
    """Supabase wrapper for visa_bot.programs table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("programs")

    @_RETRY
    async def get_active(self, girl_id: UUID) -> Program | None:
        """Get active program for a girl. Returns None if no active program."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .eq("status", "active")
            .order("program_number", desc=True)
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Program.model_validate(response.data[0])

    @_RETRY
    async def get_all(self, girl_id: UUID) -> list[Program]:
        """Get all programs for a girl."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("program_number")
            .execute()
        )
        return [Program.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Program:
        """Create a new program record."""
        response = await self._table().insert(fields).execute()
        logger.info("program_created", program_id=response.data[0]["id"])
        return Program.model_validate(response.data[0])

    @_RETRY
    async def update(self, program_id: UUID, **fields: Any) -> Program:
        """Update program fields."""
        response = (
            await self._table()
            .update(fields)
            .eq("id", str(program_id))
            .execute()
        )
        logger.info("program_updated", program_id=str(program_id))
        return Program.model_validate(response.data[0])
