"""Dev lifecycle hooks — registered only when settings.debug is True."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from aiogram import Bot, Dispatcher
    from aiogram.fsm.storage.redis import RedisStorage
    from dishka import AsyncContainer

    from call_bot.services.dev_load import DevLoadService
    from libs.config import Settings

logger = structlog.get_logger(__name__)


def register_dev_hooks(
    dp: Dispatcher,
    storage: RedisStorage,
    container: AsyncContainer,
    settings: Settings,
) -> None:
    """Register dev startup/shutdown on the dispatcher."""
    from call_bot.services.dev_load import build_manager_seeds

    seeds = build_manager_seeds(settings)
    svc: DevLoadService | None = None

    @dp.startup()
    async def dev_startup(bot: Bot, **_: object) -> None:
        nonlocal svc
        await storage.redis.flushdb()
        logger.info("redis_flushed", phase="startup")
        if seeds:
            from call_bot.services.dev_load import DevLoadService

            svc = await container.get(DevLoadService)
            await svc.seed_managers(seeds)
            logger.info("dev_managers_seeded", count=len(seeds))

    @dp.shutdown()
    async def dev_shutdown(bot: Bot, **_: object) -> None:
        try:
            if svc:
                await svc.cleanup()
                logger.info("dev_managers_cleaned")
            await storage.redis.flushdb()
            logger.info("redis_flushed", phase="shutdown")
        except Exception:
            logger.exception("dev_shutdown_error")
