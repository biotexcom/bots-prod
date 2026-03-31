"""Blacklist repository — data access for visa_bot.blacklist."""

from datetime import date
from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog

from supabase import AsyncClient
from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.blacklist import Blacklist

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class BlacklistRepository:
    """Supabase wrapper for visa_bot.blacklist table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("blacklist")

    @_RETRY
    async def get_active(self, girl_id: UUID) -> Blacklist | None:
        """Get active blacklist entry (removed_at is null)."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .is_("removed_at", "null")
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Blacklist.model_validate(response.data[0])

    @_RETRY
    async def create(self, girl_id: UUID, reason: str) -> Blacklist:
        """Add girl to blacklist."""
        response = (
            await self._table()
            .insert({"girl_id": str(girl_id), "reason": reason})
            .execute()
        )
        logger.info("blacklist_added", girl_id=str(girl_id))
        return Blacklist.model_validate(response.data[0])

    @_RETRY
    async def remove(
        self, blacklist_id: UUID, remove_reason: str, *, removed_at: date
    ) -> Blacklist:
        """Remove from blacklist (set removed_at + reason)."""
        response = (
            await self._table()
            .update(
                {
                    "removed_at": removed_at.isoformat(),
                    "remove_reason": remove_reason,
                }
            )
            .eq("id", str(blacklist_id))
            .execute()
        )
        logger.info("blacklist_removed", blacklist_id=str(blacklist_id))
        return Blacklist.model_validate(response.data[0])
