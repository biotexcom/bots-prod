"""RedisTraineeSession — Redis hash for trainee session (batch + UI state)."""

import json

import stamina
import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

_KEY_PREFIX = "call:session"
_TTL_SECONDS = 259200  # 72 hours — survives weekends (Fri evening → Mon morning)


class RedisTraineeSession:
    """Redis hash store for trainee session data.

    Key: trainee:session:{telegram_id}
    Fields: batch (JSON list of contact IDs), last_contact_id (int), msg_id (int)
    """

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def _key(self, telegram_id: int) -> str:
        return f"{_KEY_PREFIX}:{telegram_id}"

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def save_batch(
        self,
        telegram_id: int,
        batch: list[int],
        last_contact_id: int,
    ) -> None:
        """Save batch of contact IDs and last_contact_id to Redis."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(
                key,
                mapping={
                    "batch": json.dumps(batch),
                    "last_contact_id": str(last_contact_id),
                },
            )
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()
        logger.debug(
            "batch_saved",
            telegram_id=telegram_id,
            batch_size=len(batch),
            last_contact_id=last_contact_id,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_batch(self, telegram_id: int) -> list[int] | None:
        """Get batch of contact IDs from Redis. Returns None if no batch stored."""
        key = self._key(telegram_id)
        raw: str | None = await self._redis.hget(key, "batch")  # type: ignore[misc]
        if raw is None:
            return None
        await self._redis.expire(key, _TTL_SECONDS)
        return json.loads(raw)  # type: ignore[no-any-return]

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_last_contact_id(self, telegram_id: int) -> int | None:
        """Get last_contact_id for next batch pagination."""
        raw: str | None = await self._redis.hget(
            self._key(telegram_id), "last_contact_id"
        )  # type: ignore[misc]
        return int(raw) if raw is not None else None

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def save_msg_id(self, telegram_id: int, msg_id: int) -> None:
        """Save the message_id of the current card for edit."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, "msg_id", str(msg_id))
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()
        logger.debug("msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_msg_id(self, telegram_id: int) -> int | None:
        """Get the current card message_id for edit."""
        key = self._key(telegram_id)
        raw: str | None = await self._redis.hget(key, "msg_id")  # type: ignore[misc]
        if raw is None:
            return None
        await self._redis.expire(key, _TTL_SECONDS)
        return int(raw)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def save_onboarding_step(
        self,
        telegram_id: int,
        step: int,
    ) -> None:
        """Save current onboarding step (1, 2, or 3)."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, "onboarding_step", str(step))
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_onboarding_step(self, telegram_id: int) -> int | None:
        """Get current onboarding step. None if not in onboarding."""
        raw: str | None = await self._redis.hget(  # type: ignore[misc]
            self._key(telegram_id),
            "onboarding_step",
        )
        return int(raw) if raw is not None else None

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def reset_keep_cursor(self, telegram_id: int) -> None:
        """Reset session but preserve last_contact_id for batch resume."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hdel(key, "batch", "msg_id", "onboarding_step")
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()
        logger.info("session_reset_keep_cursor", telegram_id=telegram_id)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def reset(self, telegram_id: int) -> None:
        """Delete all session data for a trainee."""
        await self._redis.delete(self._key(telegram_id))
        logger.info("session_reset", telegram_id=telegram_id)
