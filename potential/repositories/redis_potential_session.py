"""Redis Hash storage for trainee UI state in the Потенциальные tab.

Key schema: pot:session:{tid}
Fields: page, filter, opened_contact_id
TTL: 30 days, refreshed on every write (architecture §6.10).

Phase S5b: thread_id and msg_id fields removed (single main message lives in
RedisTraineeSession.main_msg_id).

No @stamina.retry — per `.claude/rules/error-handling.md #4`, local Docker
Redis uses redis-py's built-in reconnection.
"""

from __future__ import annotations

from typing import Final, TypedDict

from redis.asyncio import Redis

_PREFIX: Final[str] = "pot:session"
_TTL_SECONDS: Final[int] = 30 * 86400


class PotentialUIState(TypedDict):
    page: int
    filter: str | None
    opened_contact_id: int | None
    search_query: str | None


def _key(tid: int) -> str:
    return f"{_PREFIX}:{tid}"


class RedisPotentialSession:
    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def save_ui_state(
        self,
        tid: int,
        *,
        page: int,
        filter_key: str | None,
        opened_contact_id: int | None,
        search_query: str | None = None,
    ) -> None:
        mapping = {
            "page": str(page),
            "filter": filter_key or "",
            "opened_contact_id": (
                str(opened_contact_id) if opened_contact_id is not None else ""
            ),
            "search_query": search_query or "",
        }
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(_key(tid), mapping=mapping)
            pipe.expire(_key(tid), _TTL_SECONDS)
            await pipe.execute()

    async def get_ui_state(self, tid: int) -> PotentialUIState:
        raw: dict[str, str] = await self._redis.hgetall(_key(tid))  # type: ignore[misc]
        opened = raw.get("opened_contact_id") or None
        return PotentialUIState(
            page=int(raw.get("page") or 0),
            filter=raw.get("filter") or None,
            opened_contact_id=int(opened) if opened else None,
            search_query=raw.get("search_query") or None,
        )

    async def unlink(self, tid: int) -> None:
        """Full cleanup for deactivation procedure (architecture §18)."""
        await self._redis.unlink(_key(tid))
