"""Shared bot profile — name, description, and Telegram setup.

One bot, one profile. Shared across all projects (call, visa, etc.).
"""

from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class BotDescriptionTemplates:
    """Texts for set_my_description. Per-language (no _t — set both at startup)."""

    @staticmethod
    def bot_name() -> str:
        return "Call Bot"

    @staticmethod
    def bot_description_ru() -> str:
        return (
            "Бот помогает организовать обзвон контактов: "
            "получайте списки, звоните прямо из чата "
            "и отмечайте результат каждого звонка"
        )

    @staticmethod
    def bot_description_uz() -> str:
        return (
            "Bot kontaktlarga qo'ng'iroq qilishni tashkil etadi: "
            "ro'yxatlarni oling, chat orqali qo'ng'iroq qiling "
            "va har bir qo'ng'iroq natijasini belgilang"
        )

    @staticmethod
    def short_description_ru() -> str:
        return "Бот для организации обзвона контактов и учёта результатов звонков"

    @staticmethod
    def short_description_uz() -> str:
        return "Kontaktlarga qo'ng'iroq qilish va natijalarni hisobga olish uchun bot"


async def setup_bot_info(bot: Bot) -> None:
    """Set bot name, descriptions per language at startup; remove command menu.

    Sets default (Russian) + Uzbek descriptions via Telegram language_code param.
    Suppresses TelegramRetryAfter — these are static values,
    hitting rate limit on restart is harmless.
    """
    try:
        await bot.set_my_name(BotDescriptionTemplates.bot_name())
        await bot.set_my_description(BotDescriptionTemplates.bot_description_ru())
        await bot.set_my_description(
            BotDescriptionTemplates.bot_description_uz(), language_code="uz"
        )
        await bot.set_my_short_description(
            BotDescriptionTemplates.short_description_ru()
        )
        await bot.set_my_short_description(
            BotDescriptionTemplates.short_description_uz(), language_code="uz"
        )
        await bot.delete_my_commands()
    except TelegramRetryAfter as exc:
        logger.warning("bot_info_rate_limited", retry_after=exc.retry_after)
