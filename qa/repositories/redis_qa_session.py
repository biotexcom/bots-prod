from __future__ import annotations

import json
from datetime import datetime

import redis.asyncio as redis

from libs.core.timezone import now_tashkent

_TTL: int = 86400
_KEY_PREFIX: str = "qa"


class RedisQASession:
    """Tracks the visit's message ids for tab-leave cleanup. Conversational
    memory lives in the SDK session store (libs/llm/engine/redis_session_store.py),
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
        # Stamp the last activity so the idle sweep (§11.5) never wipes a chat the
        # owner is still using — every tracked message bumps the clock.
        await self._redis.set(
            f"{_KEY_PREFIX}:{telegram_id}:last_activity",
            now_tashkent().isoformat(),
            ex=_TTL,
        )

    async def get_last_activity(self, telegram_id: int) -> datetime | None:
        raw = await self._redis.get(f"{_KEY_PREFIX}:{telegram_id}:last_activity")
        return datetime.fromisoformat(raw) if raw else None

    async def clear_activity(self, telegram_id: int) -> None:
        await self._redis.unlink(f"{_KEY_PREFIX}:{telegram_id}:last_activity")

    async def get_msg_ids(self, telegram_id: int) -> list[int]:
        key = f"{_KEY_PREFIX}:{telegram_id}:msg_ids"
        raw = await self._redis.get(key)
        if not raw:
            return []
        result: list[int] = json.loads(raw)
        return result

    async def clear(self, telegram_id: int) -> None:
        await self._redis.unlink(f"{_KEY_PREFIX}:{telegram_id}:msg_ids")
