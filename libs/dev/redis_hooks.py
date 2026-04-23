"""Dev Redis lifecycle hooks — flush on startup/shutdown, preserve session keys.

Phase S5b: preserve both `call:session:*` (trainee session, including active_tab
and main_msg_id) and `pot:session:*` (potential UI state) across dev uvicorn
reloads. Previously only `menu:*` string keys were preserved; the session
hashes were wiped, causing the "duplicate topic after reload" bug.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import structlog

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
            key_type = await redis.type(key)  # type: ignore[misc]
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
    """Write snapshotted keys back to Redis after flushdb."""
    for key, value in saved.items():
        if isinstance(value, dict):
            await redis.hset(key, mapping=value)  # type: ignore[misc]
        else:
            await redis.set(key, value)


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
        except Exception:
            logger.exception("dev_flush_shutdown_error")
