"""Shared bot profile — name, description, and Telegram setup.

One bot, one profile. Shared across all projects (call, visa, etc.).
"""

from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

from libs.i18n import _t

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class BotDescriptionTemplates:
    """Texts for set_my_description. Bilingual via _t()."""

    @staticmethod
    def bot_name() -> str:
        return "Call Bot"

    @staticmethod
    def bot_description() -> str:
        return _t(
            ru=(
                "Бот помогает организовать обзвон контактов: "
                "получайте списки, звоните прямо из чата "
                "и отмечайте результат каждого звонка"
            ),
            uz=(
                "Bot kontaktlarga qo'ng'iroq qilishni tashkil etadi: "
                "ro'yxatlarni oling, chat orqali qo'ng'iroq qiling "
                "va har bir qo'ng'iroq natijasini belgilang"
            ),
        )

    @staticmethod
    def short_description() -> str:
        return _t(
            ru="Бот для организации обзвона контактов и учёта результатов звонков",
            uz="Kontaktlarga qo'ng'iroq qilish va natijalarni hisobga olish uchun bot",
        )


async def setup_bot_info(bot: Bot) -> None:
    """Set bot name, description at startup; remove command menu.

    Suppresses TelegramRetryAfter — these are static values,
    hitting rate limit on restart is harmless.
    """
    try:
        await bot.set_my_name(BotDescriptionTemplates.bot_name())
        await bot.set_my_description(BotDescriptionTemplates.bot_description())
        await bot.set_my_short_description(BotDescriptionTemplates.short_description())
        await bot.delete_my_commands()
    except TelegramRetryAfter as exc:
        logger.warning("bot_info_rate_limited", retry_after=exc.retry_after)
