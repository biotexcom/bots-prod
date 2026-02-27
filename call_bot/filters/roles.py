"""Role-based access filters — DB-driven via ManagerReader."""

from call_bot.models.enums import ManagerRole
from call_bot.services.protocols import ManagerReader


class OwnerFilter:
    """Check if user is an active owner in the managers table."""

    __slots__ = ("_reader",)

    def __init__(self, reader: ManagerReader) -> None:
        self._reader = reader

    async def __call__(self, telegram_id: int) -> bool:
        manager = await self._reader.get_by_telegram_id(telegram_id)
        if manager is None:
            return False
        return manager.role == ManagerRole.OWNER and manager.is_active
