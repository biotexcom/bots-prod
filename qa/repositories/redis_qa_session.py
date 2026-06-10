from __future__ import annotations

import json

import redis.asyncio as redis

_TTL: int = 86400
_KEY_PREFIX: str = "qa"


class RedisQASession:
    """Tracks the visit's message ids for tab-leave cleanup. Conversational
    memory lives in the SDK session store (libs/services/redis_session_store.py),
    not here (design §2.1)."""

    __slots__ = ("_redis",)

    def __init__(self, r: redis.Redis) -> None:
        self._redis = r

    async def add_msg_id(self, telegram_id: int, msg_id: int) -> None:
        key = f"{_KEY_PREFIX}:{telegram_id}:msg_ids"
        raw = await self._redis.get(key)
        ids: list[int] = json.loads(raw) if raw else []
        ids.append(msg_id)
        await self._redis.set(key, json.dumps(ids), ex=_TTL)

    async def get_msg_ids(self, telegram_id: int) -> list[int]:
        key = f"{_KEY_PREFIX}:{telegram_id}:msg_ids"
        raw = await self._redis.get(key)
        if not raw:
            return []
        result: list[int] = json.loads(raw)
        return result

    async def clear(self, telegram_id: int) -> None:
        await self._redis.unlink(f"{_KEY_PREFIX}:{telegram_id}:msg_ids")
