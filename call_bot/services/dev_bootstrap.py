"""Dev bootstrap — seeds managers into DB for dev/test mode."""

from dataclasses import dataclass
from typing import Any

import structlog

from supabase import AsyncClient

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ManagerSeed:
    """One manager to seed into DB."""

    telegram_id: int
    name: str
    role: str
    sip_line: str | None = None


class DevBootstrapService:
    """Seeds managers on startup, removes on shutdown.

    Pattern: like WebhookResultStore(Redis) — takes AsyncClient directly.
    """

    __slots__ = ("_client", "_seeded_tg_ids")

    def __init__(self, client: AsyncClient) -> None:
        self._client = client
        self._seeded_tg_ids: list[int] = []

    async def seed_managers(self, managers: list[ManagerSeed]) -> None:
        """Upsert managers into public.managers. Idempotent."""
        for m in managers:
            row: dict[str, Any] = {
                "telegram_id": m.telegram_id,
                "name": m.name,
                "role": m.role,
                "is_active": True,
            }
            if m.sip_line:
                row["sip_line"] = m.sip_line
            await self._client.table("managers").upsert(
                row, on_conflict="telegram_id"
            ).execute()
            self._seeded_tg_ids.append(m.telegram_id)
        logger.info("dev_managers_seeded", count=len(managers))

    async def cleanup_managers(self) -> None:
        """Delete seeded managers by telegram_id."""
        if not self._seeded_tg_ids:
            return
        await (
            self._client.table("managers")
            .delete()
            .in_("telegram_id", self._seeded_tg_ids)
            .execute()
        )
        logger.info("dev_managers_cleaned", count=len(self._seeded_tg_ids))
        self._seeded_tg_ids.clear()
