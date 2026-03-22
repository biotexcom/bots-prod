"""Call-bot entry point."""

import asyncio

import sentry_sdk
import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.features import auto_discover as discover_call_features
from call_bot.providers import get_all_providers as get_call_providers
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.middleware import get_global_middleware
from libs.providers import get_libs_providers

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers."""
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in discover_call_features():
        dp.include_router(router)
    return dp


async def main() -> None:
    """Initialize and start the bot (polling only, webhook API is separate)."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            environment="development" if settings.debug else "production",
            send_default_pii=False,
        )
    logger.info("bot_starting")

    container = make_async_container(*get_libs_providers(), *get_call_providers())
    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)
    logger.info("redis_connected", url=settings.redis_url)

    dp = create_dp(storage=storage)
    dp["dishka_container"] = container
    setup_dishka(container=container, router=dp, auto_inject=True)

    if settings.debug:
        from call_bot.dev_hooks import register_dev_hooks

        register_dev_hooks(dp, storage, container, settings)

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
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
