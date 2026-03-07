"""Call-bot entry point — wires all components and starts polling."""

import asyncio
import contextlib

import structlog
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram_dialog import setup_dialogs
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.config import get_settings
from call_bot.features import auto_discover
from call_bot.features.topic.provide_menu import provide_menu
from call_bot.logging_config import setup_logging
from call_bot.middleware import get_global_middleware
from call_bot.ngrok_tunnel import start_tunnel, stop_tunnel
from call_bot.providers import get_all_providers
from call_bot.services.dev_load import DevLoadService, build_manager_seeds
from call_bot.services.protocols import WebhookResultWriter
from call_bot.webhook.server import create_webhook_app, run_webhook_server
from libs.bot_info import setup_bot_info

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers (no dialog setup)."""
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp


async def main() -> None:
    """Initialize and start the bot with webhook server."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    logger.info("bot_starting")

    container = make_async_container(*get_all_providers())

    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)
    logger.info("redis_connected", url=settings.redis_url)

    dp = create_dp(storage=storage)
    bg_factory = setup_dialogs(dp)
    setup_dishka(container=container, router=dp, auto_inject=True)

    result_store = await container.get(WebhookResultWriter)
    webhook_app = create_webhook_app(
        webhook_secret=settings.unitalk_webhook_secret,
        bot=bot,
        bg_factory=bg_factory,
        result_store=result_store,
    )

    seeds = build_manager_seeds(settings)
    bootstrap: DevLoadService | None = None
    menu_msg_id: int | None = None

    async def _on_startup() -> None:
        nonlocal bootstrap, menu_msg_id

        if seeds:
            await storage.redis.flushdb()
            logger.info("redis_flushed", phase="startup")
            bootstrap = await container.get(DevLoadService)
            await bootstrap.seed_managers(seeds)
        menu_msg_id = await provide_menu(bot)
        await setup_bot_info(bot)

        if settings.debug and settings.ngrok_auth_token:
            start_tunnel(
                port=settings.webhook_port,
                auth_token=settings.ngrok_auth_token,
                domain=settings.ngrok_domain,
            )

    async def _on_shutdown() -> None:
        if settings.debug and settings.ngrok_auth_token:
            stop_tunnel()

        if bootstrap:
            await bootstrap.cleanup()
            await storage.redis.flushdb()
            logger.info("redis_flushed", phase="shutdown")

        if menu_msg_id:
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_message(settings.owner_group_id, menu_msg_id)

    dp.startup.register(_on_startup)
    dp.shutdown.register(_on_shutdown)

    webhook_runner = await run_webhook_server(webhook_app, port=settings.webhook_port)
    logger.info("webhook_server_started", port=settings.webhook_port)

    try:
        await dp.start_polling(bot)
    finally:
        await container.close()
        await webhook_runner.cleanup()
        logger.info("bot_stopping")


if __name__ == "__main__":
    asyncio.run(main())
