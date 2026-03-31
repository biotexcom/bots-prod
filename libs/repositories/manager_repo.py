"""Manager repository -- data access layer for public.managers."""

from typing import Any

import httpx
import stamina
import structlog

from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from supabase import AsyncClient

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ManagerRepository:
    """Thin Supabase wrapper for managers table (public schema)."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    @_RETRY
    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None:
        """Get manager by Telegram ID. Returns None if not found."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("telegram_id", telegram_id)
            .execute()
        )
        if not response.data:
            return None
        logger.debug("manager_fetched", telegram_id=telegram_id, found=True)
        return Manager.model_validate(response.data[0])

    @_RETRY
    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]:
        """Get all active managers with the given role."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("role", role)
            .eq("is_active", True)
            .execute()
        )
        logger.debug(
            "active_managers_fetched",
            role=role.value,
            count=len(response.data),
        )
        return [Manager.model_validate(row) for row in response.data]

    @_RETRY
    async def get_all(self) -> list[Manager]:
        """All managers, ordered: active first, then by id."""
        response = (
            await self._client.table("managers")
            .select("*")
            .order("is_active", desc=True)
            .order("id")
            .execute()
        )
        logger.debug("all_managers_fetched", count=len(response.data))
        return [Manager.model_validate(row) for row in response.data]

    @_RETRY
    async def get_by_id(self, manager_id: int) -> Manager | None:
        """Get manager by DB id."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("id", manager_id)
            .execute()
        )
        if not response.data:
            return None
        logger.debug("manager_by_id_fetched", manager_id=manager_id, found=True)
        return Manager.model_validate(response.data[0])

    @_RETRY
    async def update_active(self, manager_id: int, *, is_active: bool) -> Manager:
        """Toggle manager active status. Returns updated Manager."""
        response = (
            await self._client.table("managers")
            .update({"is_active": is_active})
            .eq("id", manager_id)
            .execute()
        )
        logger.debug(
            "manager_active_updated",
            manager_id=manager_id,
            is_active=is_active,
        )
        return Manager.model_validate(response.data[0])

    @_RETRY
    async def upsert(self, row: dict[str, Any]) -> None:
        """Upsert a single manager by telegram_id. Idempotent."""
        await (
            self._client.table("managers")
            .upsert(row, on_conflict="telegram_id")
            .execute()
        )
        logger.debug("manager_upserted", telegram_id=row.get("telegram_id"))

    @_RETRY
    async def update_spreadsheet_id(self, manager_id: int, spreadsheet_id: str) -> None:
        """Save spreadsheet_id for a manager."""
        await (
            self._client.table("managers")
            .update({"spreadsheet_id": spreadsheet_id})
            .eq("id", manager_id)
            .execute()
        )
        logger.info("manager_spreadsheet_updated", manager_id=manager_id)

    @_RETRY
    async def delete_by_telegram_ids(self, telegram_ids: list[int]) -> None:
        """Delete managers by telegram_id list."""
        if not telegram_ids:
            return
        await (
            self._client.table("managers")
            .delete()
            .in_("telegram_id", telegram_ids)
            .execute()
        )
        logger.debug("managers_deleted", count=len(telegram_ids))
