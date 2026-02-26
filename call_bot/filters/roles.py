"""Role-based access filters."""

from aiogram.filters import Filter
from aiogram.types import Message

from call_bot.config import get_settings


class AdminFilter(Filter):
    """Allow only users whose ID is in Settings.admin_ids."""

    async def __call__(self, message: Message) -> bool:
        if message.from_user is None:
            return False
        return message.from_user.id in get_settings().admin_ids
