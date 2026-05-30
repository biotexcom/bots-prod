"""Cached membership lookup shared by the access middleware and NotManager filter.

ONE implementation of "is this telegram_id a manager? (cached)". Both the
gate-IN consumer (`ManagerAccessMiddleware`) and the gate-OUT consumer
(`NotManagerFilter`) use this class — no duplicated TTLCache + auth lookup.
Caches the raw `Manager | None` for 60s (positive AND negative): a just-added
manager may briefly (<=60s) still reach the public intake — the same accepted
staleness window as today.
"""

from __future__ import annotations

from typing import Any

from cachetools import TTLCache
from dishka import AsyncContainer

from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker


class CachedManagerLookup:
    """Resolve a manager by telegram_id with a 60s positive+negative cache."""

    __slots__ = ("_cache",)

    def __init__(self, *, ttl: float = 60.0, maxsize: int = 1_000) -> None:
        self._cache: TTLCache[int, Manager | None] = TTLCache(
            maxsize=maxsize, ttl=ttl
        )

    async def get(self, telegram_id: int, container: Any) -> Manager | None:
        """Return the manager (or None) for ``telegram_id``; cache the result."""
        if telegram_id in self._cache:
            return self._cache[telegram_id]
        request_container: AsyncContainer
        async with container() as request_container:
            reader = await request_container.get(ManagerAuthChecker)
            manager = await reader.get_by_telegram_id(telegram_id)
        self._cache[telegram_id] = manager
        return manager
