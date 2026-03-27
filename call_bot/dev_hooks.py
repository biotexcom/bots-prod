"""Dev lifecycle hooks — registered only when settings.debug is True."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from aiogram import Dispatcher, Router
    from aiogram.fsm.storage.redis import RedisStorage

    from libs.config import Settings

logger = structlog.get_logger(__name__)


def register_redis_hook_globally(dp: Dispatcher, storage: RedisStorage) -> None:
    """Redis flush on startup/shutdown. Called from main.py."""

    @dp.startup()
    async def dev_flush_startup(**_: object) -> None:
        await storage.redis.flushdb()
        logger.info("redis_flushed", phase="startup")

    @dp.shutdown()
    async def dev_flush_shutdown(**_: object) -> None:
        try:
            await storage.redis.flushdb()
            logger.info("redis_flushed", phase="shutdown")
        except Exception:
            logger.exception("dev_flush_shutdown_error")


def register_seeds_hook_handler(router: Router, settings: Settings) -> None:
    """Seed/cleanup dev managers. Called from trainee setup()."""
    from call_bot.services.dev_load import DevLoadService, build_manager_seeds

    seeds = build_manager_seeds(settings)
    if not seeds:
        return

    @router.startup()
    async def dev_seed(**kwargs: object) -> None:
        container = kwargs["dispatcher"]["dishka_container"]  # type: ignore[index]
        svc = await container.get(DevLoadService)
        await svc.seed_managers(seeds)
        logger.info("dev_managers_seeded", count=len(seeds))

    @router.shutdown()
    async def dev_cleanup(**kwargs: object) -> None:
        try:
            container = kwargs["dispatcher"]["dishka_container"]  # type: ignore[index]
            svc = await container.get(DevLoadService)
            await svc.cleanup()
            logger.info("dev_managers_cleaned")
        except Exception:
            logger.exception("dev_cleanup_error")
