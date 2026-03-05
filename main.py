"""Call-bot entry point — wires all components and starts polling."""

import asyncio
import contextlib

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram_dialog import setup_dialogs
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.config import Settings, get_settings
from call_bot.features import auto_discover
from call_bot.features.topic.provide_menu import provide_menu
from call_bot.logging_config import setup_logging
from call_bot.middleware import get_global_middleware
from call_bot.ngrok_tunnel import start_tunnel, stop_tunnel
from call_bot.providers import get_all_providers
from call_bot.services.dev_load import DevLoadService, ManagerSeed
from call_bot.services.protocols import WebhookResultWriter
from call_bot.templates.bot_description import BotDescriptionTemplates
from call_bot.webhook.server import create_webhook_app, run_webhook_server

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


def _build_manager_seeds(settings: Settings) -> list[ManagerSeed]:
    """Build seed list from env variables. Empty if no IDs configured."""
    seeds: list[ManagerSeed] = []
    if settings.owner_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.owner_telegram_id,
                name="Owner",
                role="owner",
            )
        )
    if settings.trainee_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.trainee_telegram_id,
                name="Trainee",
                role="trainee",
                sip_line=settings.trainee_sip_line,
            )
        )
    return seeds


def create_dp(storage: BaseStorage | None = None) -> Dispatcher:
    """Build Dispatcher with middleware and routers (no dialog setup)."""
    if storage is None:
        storage = RedisStorage.from_url(
            get_settings().redis_url,
            key_builder=DefaultKeyBuilder(with_destiny=True),
        )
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

    storage = RedisStorage.from_url(
        settings.redis_url,
        key_builder=DefaultKeyBuilder(with_destiny=True),
    )
    logger.info("redis_connected", url=settings.redis_url)
    dp = create_dp(storage=storage)
    bg_factory = setup_dialogs(dp)

    container = make_async_container(*get_all_providers())
    setup_dishka(container=container, router=dp, auto_inject=True)
    dp.shutdown.register(container.close)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # Get WebhookResultWriter from DI container (composition root — OK per DI rules)
    result_store = await container.get(WebhookResultWriter)

    # Create webhook server
    webhook_app = create_webhook_app(
        webhook_secret=settings.unitalk_webhook_secret,
        bot=bot,
        bg_factory=bg_factory,
        result_store=result_store,
    )

    seeds = _build_manager_seeds(settings)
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
        await _setup_bot_info(bot)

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

    # Start webhook server (non-blocking), then run polling (blocking)
    webhook_runner = await run_webhook_server(webhook_app, port=settings.webhook_port)
    logger.info("webhook_server_started", port=settings.webhook_port)

    try:
        await dp.start_polling(bot)
    finally:
        await webhook_runner.cleanup()
        await storage.close()
        logger.info("redis_closed")
        logger.info("bot_stopping")


if __name__ == "__main__":
    asyncio.run(main())
