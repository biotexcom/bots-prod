"""Dev Redis lifecycle hooks — flush on startup/shutdown, preserve session keys.

Preserves `menu:*` strings, and `call:session:*` + `pot:session:*` hashes so
uvicorn reloads don't wipe trainee state between edits.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import structlog
from redis.exceptions import RedisError

if TYPE_CHECKING:
    from aiogram import Dispatcher
    from aiogram.fsm.storage.redis import RedisStorage
    from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

# Match patterns in priority order. `menu:*` is a string key; the session
# prefixes are hashes — we preserve both shapes.
_PRESERVED_PATTERNS: Final[tuple[str, ...]] = (
    "menu:*",
    "call:session:*",
    "pot:session:*",
)


async def _snapshot_preserved(redis: Redis) -> dict[str, str | dict[str, str]]:
    """Read all keys matching preserved patterns; return a snapshot of values."""
    saved: dict[str, str | dict[str, str]] = {}
    for pattern in _PRESERVED_PATTERNS:
        async for key in redis.scan_iter(pattern):
            key_type = await redis.type(key)
            if key_type == "string":
                value = await redis.get(key)
                if value is not None:
                    saved[key] = value
            elif key_type == "hash":
                hash_value = await redis.hgetall(key)  # type: ignore[misc]
                if hash_value:
                    saved[key] = hash_value
    return saved


async def _restore_preserved(
    redis: Redis, saved: dict[str, str | dict[str, str]]
) -> None:
    """Write snapshotted keys back to Redis after flushdb (single pipeline)."""
    if not saved:
        return
    async with redis.pipeline(transaction=False) as pipe:
        for key, value in saved.items():
            if isinstance(value, dict):
                pipe.hset(key, mapping=value)
            else:
                pipe.set(key, value)
        await pipe.execute()


def register_redis_hook_globally(dp: Dispatcher, storage: RedisStorage) -> None:
    """Redis flush on startup/shutdown, preserving menu and session keys."""

    @dp.startup()
    async def dev_flush_startup(**_: object) -> None:
        redis = storage.redis
        saved = await _snapshot_preserved(redis)
        await redis.flushdb()
        await _restore_preserved(redis, saved)
        logger.info(
            "redis_flushed",
            phase="startup",
            preserved_keys=len(saved),
        )

    @dp.shutdown()
    async def dev_flush_shutdown(**_: object) -> None:
        redis = storage.redis
        try:
            saved = await _snapshot_preserved(redis)
            await redis.flushdb()
            await _restore_preserved(redis, saved)
            logger.info(
                "redis_flushed",
                phase="shutdown",
                preserved_keys=len(saved),
            )
        except (RedisError, ConnectionError, TimeoutError):
            logger.exception("dev_flush_shutdown_error")
