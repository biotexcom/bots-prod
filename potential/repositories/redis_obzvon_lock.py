"""Redis cache-aside flag store for the obzvon discipline gate.

Key schema: call:obzvon_lock:{tid}  (string "1"/"0")
TTL: 2 days — a safety net only. The nightly Tashkent-midnight sweep rebuilds
every flag, so the TTL just garbage-collects flags of trainees who went inactive.

No @stamina.retry — per `.claude/rules/error-handling.md #4`, local Docker Redis
uses redis-py's built-in reconnection. Fail-open on a transient blip is handled
one layer up in ObzvonGateService (graceful degradation, error-handling.md §5).
"""

from __future__ import annotations

from typing import Final

from redis.asyncio import Redis

_KEY: Final[str] = "call:obzvon_lock:{tid}"
_TTL_SECONDS: Final[int] = 2 * 24 * 60 * 60


class RedisObzvonLock:
    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def get(self, telegram_id: int) -> bool | None:
        """Cached flag. None = no key yet (cold cache → caller treats as unlocked)."""
        raw = await self._redis.get(_KEY.format(tid=telegram_id))
        if raw is None:
            return None
        return bool(raw == "1")  # redis-py get() is typed Any → pin to bool

    async def set(self, telegram_id: int, locked: bool) -> None:
        await self._redis.set(
            _KEY.format(tid=telegram_id), "1" if locked else "0", ex=_TTL_SECONDS
        )
