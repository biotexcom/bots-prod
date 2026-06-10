from __future__ import annotations

import json

import redis.asyncio as redis

_TTL: int = 86400
# 7 days, matches the FSM RedisStorage safety net (design §4 / §12.14) so an
# abandoned visit's history expires even if no explicit cleanup ran.
_HISTORY_TTL: int = 604800
_MAX_PAIRS: int = 20
_MAX_CHARS: int = 6000
_KEY_PREFIX: str = "qa"


def _trim_pairs(pairs: list[list[str]]) -> list[list[str]]:
    """Drop the oldest WHOLE (question, answer) pairs until under both soft caps;
    never half a pair (design §12.15) and never below one pair."""
    trimmed = list(pairs)
    while len(trimmed) > 1 and (
        len(trimmed) > _MAX_PAIRS
        or sum(len(q) + len(a) for q, a in trimmed) > _MAX_CHARS
    ):
        trimmed.pop(0)
    return trimmed


class RedisQASession:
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

    async def add_pair(self, telegram_id: int, question: str, answer: str) -> None:
        key = f"{_KEY_PREFIX}:{telegram_id}:history"
        raw = await self._redis.get(key)
        pairs: list[list[str]] = json.loads(raw) if raw else []
        pairs.append([question, answer])
        pairs = _trim_pairs(pairs)
        await self._redis.set(key, json.dumps(pairs), ex=_HISTORY_TTL)

    async def get_pairs(self, telegram_id: int) -> list[tuple[str, str]]:
        key = f"{_KEY_PREFIX}:{telegram_id}:history"
        raw = await self._redis.get(key)
        if not raw:
            return []
        return [(q, a) for q, a in json.loads(raw)]

    async def clear(self, telegram_id: int) -> None:
        await self._redis.unlink(
            f"{_KEY_PREFIX}:{telegram_id}:msg_ids",
            f"{_KEY_PREFIX}:{telegram_id}:history",
        )
