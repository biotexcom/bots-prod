"""Dev Redis lifecycle hooks — flush on startup/shutdown, preserve menu keys."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from aiogram import Dispatcher
    from aiogram.fsm.storage.redis import RedisStorage

logger = structlog.get_logger(__name__)


def register_redis_hook_globally(dp: Dispatcher, storage: RedisStorage) -> None:
    """Redis flush on startup/shutdown. Preserves menu:* keys across flush."""

    @dp.startup()
    async def dev_flush_startup(**_: object) -> None:
        redis = storage.redis
        menu_keys = [k async for k in redis.scan_iter("menu:*")]
        saved = {k: await redis.get(k) for k in menu_keys}

        await redis.flushdb()

        for k, v in saved.items():
            if v is not None:
                await redis.set(k, v)

        logger.info(
            "redis_flushed",
            phase="startup",
            preserved_keys=len(saved),
        )

    @dp.shutdown()
    async def dev_flush_shutdown(**_: object) -> None:
        """Flush Redis but preserve menu keys for next startup."""
        redis = storage.redis
        try:
            menu_keys = [k async for k in redis.scan_iter("menu:*")]
            saved = {k: await redis.get(k) for k in menu_keys}
            await redis.flushdb()
            for k, v in saved.items():
                if v is not None:
                    await redis.set(k, v)
            logger.info(
                "redis_flushed",
                phase="shutdown",
                preserved_keys=len(saved),
            )
        except Exception:
            logger.exception("dev_flush_shutdown_error")
