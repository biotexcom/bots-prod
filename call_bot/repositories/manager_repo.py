"""Manager repository -- data access layer for public.managers."""

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from supabase import AsyncClient


class ManagerRepository:
    """Thin Supabase wrapper for managers table (public schema)."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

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
        return Manager.model_validate(response.data[0])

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
