"""Webhook result store — Redis hash for pending call results."""

import json
from dataclasses import dataclass
from typing import Any

from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class CallResult:
    """Call result from Unitalk webhook."""

    call_state: str  # "reached" or "not_reached"
    seconds_talk: int


_KEY_PREFIX = "webhook:call_results"
_TTL_SECONDS = 3600  # 1 hour safety net


class WebhookResultStore:
    """Redis hash store for pending webhook call results.

    Key: webhook:call_results:{telegram_id}
    Field: contact_id
    Value: JSON-encoded CallResult
    """

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def store_result(
        self,
        telegram_id: int,
        contact_id: int,
        call_state: str,
        seconds_talk: int,
    ) -> None:
        """Store a call result for a manager's contact."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        value = json.dumps({"call_state": call_state, "seconds_talk": seconds_talk})
        await self._redis.hset(key, str(contact_id), value)  # type: ignore[misc]
        await self._redis.expire(key, _TTL_SECONDS)

    async def get_results(self, telegram_id: int) -> dict[int, CallResult]:
        """Get all pending results for a manager (non-destructive)."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        raw: dict[Any, Any] = await self._redis.hgetall(key)  # type: ignore[misc]
        return {
            int(k): CallResult(**json.loads(v))
            for k, v in raw.items()
        }

    async def consume_results(self, telegram_id: int) -> dict[int, CallResult]:
        """Get and delete all pending results for a manager."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        raw: dict[Any, Any] = await self._redis.hgetall(key)  # type: ignore[misc]
        if not raw:
            return {}
        await self._redis.delete(key)
        return {
            int(k): CallResult(**json.loads(v))
            for k, v in raw.items()
        }
