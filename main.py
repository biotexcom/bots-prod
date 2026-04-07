"""Call-bot entry point."""

import asyncio

import asyncpg
import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.features import auto_discover as discover_call_features
from call_bot.providers import get_all_providers as get_call_providers
from db.migrate import run_migrations
from libs.bot_info import setup_bot_info
from libs.common.telegram_error_handler import setup_telegram_error_handler
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.middleware import get_global_middleware
from libs.middleware.dispatcher.throttle import ThrottleMiddleware
from libs.providers import get_libs_providers
from libs.templates.bot_description import BotDescriptionTemplates as t
from visa_bot.features import auto_discover as discover_visa_features
from visa_bot.providers import get_all_providers as get_visa_providers

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers."""
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    dp.callback_query.middleware(ThrottleMiddleware())
    for router in discover_call_features():
        dp.include_router(router)
    for router in discover_visa_features():
        dp.include_router(router)
    return dp


async def main() -> None:
    """Initialize and start the bot (polling only, webhook API is separate)."""
    loop = asyncio.get_running_loop()
    loop.set_task_factory(asyncio.eager_task_factory)
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    logger.info("bot_starting")

    container = make_async_container(
        *get_libs_providers(),
        *get_call_providers(),
        *get_visa_providers(),
    )
    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)

    setup_telegram_error_handler(
        bot,
        settings.error_topic_group_id,
        settings.error_topic_id,
    )

    await setup_bot_info(
        bot,
        name=t.bot_name(),
        description_ru=t.description_ru(),
        description_uz=t.description_uz(),
        short_description_ru=t.short_description_ru(),
        short_description_uz=t.short_description_uz(),
    )
    logger.info("bot_info_set")

    logger.info("redis_connected", url=settings.redis_url)

    pool = await container.get(asyncpg.Pool)
    try:
        await run_migrations(pool)
    except Exception:
        logger.exception("migrations_failed_bot_cannot_start")
        raise

    dp = create_dp(storage=storage)
    dp["dishka_container"] = container
    setup_dishka(container=container, router=dp, auto_inject=True)

    if settings.debug:
        from libs.dev.redis_hooks import register_redis_hook_globally

        register_redis_hook_globally(dp, storage)

        from libs.dev.seed import run_seed

        try:
            await run_seed(pool)
        except Exception:
            logger.exception("dev_seed_failed")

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
    import uvloop

    uvloop.run(main())
