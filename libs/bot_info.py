"""Shared bot profile setup — parameterized for multi-domain monorepo."""

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

logger = structlog.get_logger(__name__)


async def setup_bot_info(
    bot: Bot,
    *,
    name: str,
    description_ru: str,
    description_uz: str,
    short_description_ru: str,
    short_description_uz: str,
) -> None:
    """Set bot name, descriptions per language at startup; remove command menu.

    Accepts all texts as parameters — each domain provides its own templates.
    Suppresses TelegramRetryAfter — these are static values,
    hitting rate limit on restart is harmless.
    """
    try:
        await bot.set_my_name(name)
        await bot.set_my_description(description_ru)
        await bot.set_my_description(description_uz, language_code="uz")
        await bot.set_my_short_description(short_description_ru)
        await bot.set_my_short_description(short_description_uz, language_code="uz")
        await bot.delete_my_commands()
    except TelegramRetryAfter as exc:
        logger.warning("bot_info_rate_limited", retry_after=exc.retry_after)
