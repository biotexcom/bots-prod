"""Call-bot entry point — wires all components and starts polling."""

import asyncio

import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.features import auto_discover
from call_bot.prod.hooks import BotInfoHook, MenuMessageHook
from call_bot.providers import get_all_providers
from call_bot.services.dev_load import build_manager_seeds
from libs.common.notify_error import format_error_message, notify_error_topic
from libs.config import get_settings
from libs.lifecycle import LifecycleManager
from libs.logging_config import setup_logging
from libs.middleware import NotifyCallback, get_global_middleware
from libs.providers import get_libs_providers

logger = structlog.get_logger(__name__)


def create_dp(
    storage: BaseStorage,
    notify: NotifyCallback | None = None,
) -> Dispatcher:
    """Build Dispatcher with middleware and routers."""
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware(notify=notify):
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp


async def main() -> None:
    """Initialize and start the bot (polling only, webhook API is separate)."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    logger.info("bot_starting")

    container = make_async_container(*get_libs_providers(), *get_all_providers())

    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)
    logger.info("redis_connected", url=settings.redis_url)

    async def _notify_errors(bot: Bot, exc: Exception, user_id: int | None) -> None:
        text = format_error_message(exc, user_id)
        await notify_error_topic(
            bot,
            settings.call.topic_group_id,
            settings.call.error_topic_id,
            text,
        )

    dp = create_dp(storage=storage, notify=_notify_errors)
    setup_dishka(container=container, router=dp, auto_inject=True)

    # --- Lifecycle hooks ---
    lifecycle = LifecycleManager()
    lifecycle.register(BotInfoHook())
    lifecycle.register(MenuMessageHook())

    seeds = build_manager_seeds(settings)
    if settings.debug and seeds:
        from call_bot.dev.hooks import DevRedisHook, DevSeedHook

        lifecycle.register(DevRedisHook(storage))
        lifecycle.register(DevSeedHook(container, seeds))

    if settings.debug and settings.call.ngrok_auth_token:
        from call_bot.dev.hooks import NgrokHook

        lifecycle.register(
            NgrokHook(
                port=settings.call.webhook_port,
                auth_token=settings.call.ngrok_auth_token,
                domain=settings.call.ngrok_domain,
            )
        )

    async def _on_startup(bot: Bot, **_: object) -> None:
        await lifecycle.startup(bot, settings)
        from call_bot.services.call_poller import CallPollerService

        poller_service = await container.get(CallPollerService)
        await poller_service.restore_active_pollers()

    async def _on_shutdown(bot: Bot, **_: object) -> None:
        await lifecycle.shutdown(bot, settings)

    dp.startup.register(_on_startup)
    dp.shutdown.register(_on_shutdown)

    try:
        await dp.start_polling(bot)
    finally:
        for coro, label in [
            (container.close(), "container_close"),
            (bot.session.close(), "bot_session_close"),
        ]:
            try:
                await coro
            except Exception:
                logger.exception("shutdown_error", step=label)
        logger.info("bot_stopping")


if __name__ == "__main__":
    asyncio.run(main())
