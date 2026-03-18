"""Dev data loader — seeds managers on startup, cleans up on shutdown."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog

from call_bot.repositories.protocols import ContactBulkDeleter
from libs.repositories.protocols import ManagerBulkDeleter, ManagerBulkWriter

if TYPE_CHECKING:
    from libs.config import Settings

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ManagerSeed:
    """One manager to seed into DB."""

    telegram_id: int
    name: str
    role: str


def build_manager_seeds(settings: "Settings") -> list[ManagerSeed]:
    """Build seed list from env variables. Empty if no IDs configured."""
    seeds: list[ManagerSeed] = []
    if settings.call.owner_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.call.owner_telegram_id,
                name="Owner",
                role="owner",
            )
        )
    if settings.call.trainee_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.call.trainee_telegram_id,
                name="Trainee",
                role="trainee",
            )
        )
    return seeds


class DevLoadService:
    """Seeds managers on startup, removes managers + contacts on shutdown."""

    __slots__ = (
        "_contact_deleter",
        "_manager_deleter",
        "_manager_writer",
        "_seeded_tg_ids",
    )

    def __init__(
        self,
        *,
        manager_writer: ManagerBulkWriter,
        manager_deleter: ManagerBulkDeleter,
        contact_deleter: ContactBulkDeleter,
    ) -> None:
        self._manager_writer = manager_writer
        self._manager_deleter = manager_deleter
        self._contact_deleter = contact_deleter
        self._seeded_tg_ids: set[int] = set()

    async def seed_managers(self, managers: list[ManagerSeed]) -> None:
        """Upsert managers into public.managers. Idempotent."""
        for m in managers:
            row: dict[str, Any] = {
                "telegram_id": m.telegram_id,
                "name": m.name,
                "role": m.role,
                "is_active": True,
            }
            await self._manager_writer.upsert(row)
            self._seeded_tg_ids.add(m.telegram_id)
        logger.info("dev_managers_seeded", count=len(managers))

    async def cleanup(self) -> None:
        """Delete seeded managers and all contacts."""
        if self._seeded_tg_ids:
            ids = sorted(self._seeded_tg_ids)
            await self._manager_deleter.delete_by_telegram_ids(ids)
            logger.info("dev_managers_cleaned", count=len(self._seeded_tg_ids))
            self._seeded_tg_ids.clear()
        await self._contact_deleter.delete_all()
        logger.info("dev_contacts_cleaned")
