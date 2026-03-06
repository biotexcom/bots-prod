"""Manager repository -- data access layer for public.managers."""

from typing import Any

import httpx
import stamina

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from supabase import AsyncClient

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
        """Get trainee by Telegram ID. Returns None if not found."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("telegram_id", telegram_id)
            .execute()
        )
        if not response.data:
            return None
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
        return Manager.model_validate(response.data[0])

    @_RETRY
    async def upsert(self, row: dict[str, Any]) -> None:
        """Upsert a single manager by telegram_id. Idempotent."""
        await (
            self._client.table("managers")
            .upsert(row, on_conflict="telegram_id")
            .execute()
        )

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
