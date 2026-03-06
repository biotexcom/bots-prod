"""Production lifecycle — startup and shutdown hooks."""

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.fsm.storage.base import BaseStorage
from dishka import AsyncContainer

from call_bot.features.topic.provide_menu import provide_menu
from call_bot.templates.bot_description import BotDescriptionTemplates

logger = structlog.get_logger(__name__)


async def _setup_bot_info(bot: Bot) -> None:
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


async def on_startup(bot: Bot) -> int | None:
    """Prod startup: send menu + set bot info. Returns menu message ID."""
    menu_msg_id = await provide_menu(bot)
    await _setup_bot_info(bot)
    logger.info("prod_startup_complete")
    return menu_msg_id


async def on_shutdown(container: AsyncContainer, storage: BaseStorage) -> None:
    """Prod shutdown: close DI container + storage."""
    await container.close()
    await storage.close()
    logger.info("prod_shutdown_complete")
