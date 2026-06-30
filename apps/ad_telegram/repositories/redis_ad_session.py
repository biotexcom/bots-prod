"""Redis-backed ad-intake session: anchor + greeting msg ids + submitted flag.

All keys TTL 24h — the ad flow is strictly 24h regardless of the global
RedisStorage FSM TTL. The anchor key is the liveness source of truth.
"""

from __future__ import annotations

import redis.asyncio as redis

_TTL: int = 86_400  # 24h
_PREFIX = "ad"


class RedisAdSession:
    __slots__ = ("_redis",)

    def __init__(self, r: redis.Redis) -> None:
        self._redis = r

    async def save_anchor(self, telegram_id: int, message_id: int) -> None:
        await self._redis.set(self._flow_key(telegram_id), message_id, ex=_TTL)

    async def get_anchor(self, telegram_id: int) -> int | None:
        raw = await self._redis.get(self._flow_key(telegram_id))
        return int(raw) if raw is not None else None

    async def save_greeting(self, telegram_id: int, message_id: int) -> None:
        await self._redis.set(self._greeting_key(telegram_id), message_id, ex=_TTL)

    async def get_greeting(self, telegram_id: int) -> int | None:
        raw = await self._redis.get(self._greeting_key(telegram_id))
        return int(raw) if raw is not None else None

    async def clear_flow(self, telegram_id: int) -> None:
        await self._redis.unlink(
            self._flow_key(telegram_id), self._greeting_key(telegram_id)
        )

    async def set_submitted(self, telegram_id: int) -> None:
        await self._redis.set(self._submitted_key(telegram_id), "1", ex=_TTL)

    async def is_submitted(self, telegram_id: int) -> bool:
        return bool(await self._redis.exists(self._submitted_key(telegram_id)))

    @staticmethod
    def _flow_key(tid: int) -> str:
        return f"{_PREFIX}:flow:{tid}"

    @staticmethod
    def _greeting_key(tid: int) -> str:
        return f"{_PREFIX}:greeting:{tid}"

    @staticmethod
    def _submitted_key(tid: int) -> str:
        return f"{_PREFIX}:submitted:{tid}"
