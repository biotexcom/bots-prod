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

    Only calls set_* when the current value differs from the desired one.
    This avoids burning Telegram rate limits on every restart.
    """
    try:
        updated = 0

        current_name = await bot.get_my_name()
        if current_name.name != name:
            await bot.set_my_name(name)
            updated += 1

        current_desc = await bot.get_my_description()
        if current_desc.description != description_ru:
            await bot.set_my_description(description_ru)
            updated += 1

        current_desc_uz = await bot.get_my_description(language_code="uz")
        if current_desc_uz.description != description_uz:
            await bot.set_my_description(description_uz, language_code="uz")
            updated += 1

        current_short = await bot.get_my_short_description()
        if current_short.short_description != short_description_ru:
            await bot.set_my_short_description(short_description_ru)
            updated += 1

        current_short_uz = await bot.get_my_short_description(language_code="uz")
        if current_short_uz.short_description != short_description_uz:
            await bot.set_my_short_description(short_description_uz, language_code="uz")
            updated += 1

        await bot.delete_my_commands()

        if updated:
            logger.info("bot_info_updated", fields=updated)
        else:
            logger.debug("bot_info_unchanged")
    except TelegramRetryAfter as exc:
        logger.warning("bot_info_rate_limited", retry_after=exc.retry_after)
