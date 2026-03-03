"""Call-bot entry point — wires all components and starts polling."""

import asyncio

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram.types import BotCommand
from aiogram_dialog import setup_dialogs
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.config import get_settings
from call_bot.features import auto_discover
from call_bot.features.topic.provide_menu import provide_menu
from call_bot.logging_config import setup_logging
from call_bot.middleware import get_global_middleware
from call_bot.providers import get_all_providers
from call_bot.templates.bot_description import BotDescriptionTemplates

logger = structlog.get_logger(__name__)


async def _setup_bot_info(bot: Bot) -> None:
    """Set bot name, description, and commands at startup."""
    await bot.set_my_name(BotDescriptionTemplates.bot_name())
    await bot.set_my_description(BotDescriptionTemplates.bot_description())
    await bot.set_my_short_description(BotDescriptionTemplates.short_description())
    await bot.set_my_commands(
        [
            BotCommand(
                command="start", description=BotDescriptionTemplates.cmd_start()
            ),
            BotCommand(command="help", description=BotDescriptionTemplates.cmd_help()),
        ]
    )


def create_dp(storage: BaseStorage | None = None) -> Dispatcher:
    """Build Dispatcher with middleware, routers, and dialog setup."""
    if storage is None:
        storage = RedisStorage.from_url(get_settings().redis_url)
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    setup_dialogs(dp)
    return dp


async def main() -> None:
    """Initialize and start the bot."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    logger.info("bot_starting")

    dp = create_dp()
    container = make_async_container(*get_all_providers())
    setup_dishka(container=container, router=dp, auto_inject=True)
    dp.shutdown.register(container.close)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    async def _on_startup() -> None:
        await provide_menu(bot)
        await _setup_bot_info(bot)

    dp.startup.register(_on_startup)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
