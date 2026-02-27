"""Call-bot entry point — wires all components and starts polling."""

import asyncio

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dishka import AsyncContainer, make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.config import get_settings
from call_bot.dialogs.manager import manager_dialog
from call_bot.handlers import get_all_routers
from call_bot.logging_config import setup_logging
from call_bot.middlewares.error_handler import TelegramErrorMiddleware
from call_bot.middlewares.logging_context import LoggingContextMiddleware
from call_bot.providers.infra_provider import InfraProvider
from call_bot.providers.service_provider import ServiceProvider

logger = structlog.get_logger(__name__)


def create_container() -> AsyncContainer:
    """Build Dishka async container with all providers."""
    return make_async_container(
        InfraProvider(),
        ServiceProvider(),
    )


def create_dp() -> Dispatcher:
    """Build Dispatcher with middleware, routers, and dialog setup.

    Order:
    1. Middleware: error -> logging (outer, on dp.update)
    2. Routers: dialog first, then auto-discovered handlers
    3. setup_dialogs() after all routers
    """
    dp = Dispatcher(storage=MemoryStorage())

    dp.update.outer_middleware(TelegramErrorMiddleware())
    dp.update.outer_middleware(LoggingContextMiddleware())

    dp.include_router(manager_dialog)
    for router in get_all_routers():
        dp.include_router(router)

    setup_dialogs(dp)

    return dp


async def main() -> None:
    """Initialize and start the bot."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    logger.info("bot_starting")

    dp = create_dp()
    container = create_container()

    setup_dishka(container=container, router=dp, auto_inject=True)
    dp.shutdown.register(container.close)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
