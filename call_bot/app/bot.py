"""Bot factory — creates Bot instance with default properties."""

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from call_bot.config import Settings


def create_bot(settings: Settings) -> Bot:
    """Create Bot with HTML parse mode."""
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
