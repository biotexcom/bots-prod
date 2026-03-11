"""Webhook result store — Redis hash for pending call results."""

import json
from dataclasses import dataclass
from typing import Any

import stamina
import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class CallResult:
    """Call result from Unitalk webhook."""

    unitalk_state: str  # raw Unitalk state: ANSWER, BUSY, NO_ANSWER, CANCEL, etc.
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

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def store_result(
        self,
        telegram_id: int,
        contact_id: int,
        unitalk_state: str,
        seconds_talk: int,
    ) -> None:
        """Store a call result for a trainee's contact."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        value = json.dumps(
            {"unitalk_state": unitalk_state, "seconds_talk": seconds_talk}
        )
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, str(contact_id), value)
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()
        logger.info(
            "result_stored",
            telegram_id=telegram_id,
            contact_id=contact_id,
            unitalk_state=unitalk_state,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def has_result(self, telegram_id: int, contact_id: int) -> bool:
        """Non-destructive check if a result exists for a contact."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        return bool(await self._redis.hexists(key, str(contact_id)))  # type: ignore[misc]

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def consume_results(self, telegram_id: int) -> dict[int, CallResult]:
        """Get and delete all pending results for a trainee."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        raw: dict[Any, Any] = await self._redis.hgetall(key)  # type: ignore[misc]
        if not raw:
            return {}
        await self._redis.delete(key)
        logger.info("results_consumed", telegram_id=telegram_id, count=len(raw))
        return {int(k): CallResult(**json.loads(v)) for k, v in raw.items()}
