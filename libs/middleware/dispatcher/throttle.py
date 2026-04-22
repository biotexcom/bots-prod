"""ThrottleMiddleware — in-memory callback_query debounce."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog
from aiogram import BaseMiddleware
from cachetools import TTLCache

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiogram.types import CallbackQuery

logger = structlog.get_logger(__name__)


class ThrottleMiddleware(BaseMiddleware):
    """Block duplicate callback_query from same user+data within TTL.

    Uses in-memory TTLCache — no Redis, no I/O, ~50ns per check.
    Entries auto-expire after TTL seconds.
    """

    __slots__ = ("_cache",)

    def __init__(self, ttl: float = 1.0) -> None:
        self._cache: TTLCache[tuple[int, str], bool] = TTLCache(
            maxsize=10_000,
            ttl=ttl,
        )

    async def __call__(  # type: ignore[override]
        self,
        handler: Callable[[CallbackQuery, dict[str, Any]], Awaitable[Any]],
        event: CallbackQuery,
        data: dict[str, Any],
    ) -> Any:
        key = (event.from_user.id, event.data or "")
        if key in self._cache:
            logger.debug("throttle_blocked", user_id=event.from_user.id)
            await event.answer()
            return None
        self._cache[key] = True
        try:
            return await handler(event, data)
        finally:
            self._cache.pop(key, None)
