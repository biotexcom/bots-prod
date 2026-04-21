"""Redis Hash storage for trainee UI state in the ⭐ Потенциальные topic.

Key schema: pot:session:{tid}
Fields: thread_id, msg_id, page, filter, opened_contact_id
TTL: 30 days, refreshed on every write (architecture §6.10).

No @stamina.retry — per `.claude/rules/error-handling.md #4`, local Docker
Redis uses redis-py's built-in reconnection; webhook HTTP boundary keeps
`try/except (ConnectionError, TimeoutError)` for 500 responses. Stamina
here would duplicate retry budget.
"""

from __future__ import annotations

from typing import Final, TypedDict

from redis.asyncio import Redis

_PREFIX: Final[str] = "pot:session"
_TTL_SECONDS: Final[int] = 30 * 86400


class PotentialUIState(TypedDict):
    """Tightened return shape for `get_ui_state` (no more `dict[str, Any]`)."""

    page: int
    filter: str | None
    opened_contact_id: int | None


def _key(tid: int) -> str:
    return f"{_PREFIX}:{tid}"


class RedisPotentialSession:
    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def _set_field(self, tid: int, field: str, value: str) -> None:
        """Non-transactional pipeline: HSET + EXPIRE in one round-trip.

        Per redis-patterns §8 — non-transactional pipeline is the right tool
        for "set then refresh TTL": no atomicity needed, one network hop.
        """
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(_key(tid), field, value)
            pipe.expire(_key(tid), _TTL_SECONDS)
            await pipe.execute()

    async def save_thread_id(self, tid: int, thread_id: int) -> None:
        await self._set_field(tid, "thread_id", str(thread_id))

    async def get_thread_id(self, tid: int) -> int | None:
        raw: str | None = await self._redis.hget(_key(tid), "thread_id")  # type: ignore[misc]
        return int(raw) if raw is not None else None

    async def clear_thread_id(self, tid: int) -> None:
        await self._redis.hdel(_key(tid), "thread_id", "msg_id")  # type: ignore[misc]

    async def save_msg_id(self, tid: int, msg_id: int) -> None:
        await self._set_field(tid, "msg_id", str(msg_id))

    async def get_msg_id(self, tid: int) -> int | None:
        raw: str | None = await self._redis.hget(_key(tid), "msg_id")  # type: ignore[misc]
        return int(raw) if raw is not None else None

    async def clear_msg_id(self, tid: int) -> None:
        await self._redis.hdel(_key(tid), "msg_id")  # type: ignore[misc]

    async def save_ui_state(
        self,
        tid: int,
        *,
        page: int,
        filter_key: str | None,
        opened_contact_id: int | None,
    ) -> None:
        mapping = {
            "page": str(page),
            "filter": filter_key or "",
            "opened_contact_id": (
                str(opened_contact_id) if opened_contact_id is not None else ""
            ),
        }
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(_key(tid), mapping=mapping)
            pipe.expire(_key(tid), _TTL_SECONDS)
            await pipe.execute()

    async def get_ui_state(self, tid: int) -> PotentialUIState:
        # Redis Hash stores strings; empty string means "unset" (see save_ui_state).
        # `.get(...) or None` — "missing or empty → None" (python-idioms §7).
        raw: dict[str, str] = await self._redis.hgetall(_key(tid))  # type: ignore[misc]
        opened = raw.get("opened_contact_id") or None
        return PotentialUIState(
            page=int(raw.get("page") or 0),
            filter=raw.get("filter") or None,
            opened_contact_id=int(opened) if opened else None,
        )

    async def unlink(self, tid: int) -> None:
        """Full cleanup for deactivation procedure (architecture §18)."""
        await self._redis.unlink(_key(tid))
