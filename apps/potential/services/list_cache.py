"""In-memory per-trainee cache of folded list rows (Bug #4).

Allowed in memory by the project rule: "TTLCaches with acceptable post-restart
cache miss". Single-process/single-worker (main.md) → no cross-process coherency
concern. events_isolation serialises same-FSM-key handlers, so same-tid cache
read/write never races; different tids touch different keys. No lock needed.

The cache holds the UNFILTERED, folded `list[CandidateRow]` for one trainee.
Pagination / filter / sub-filter / search are pure post-fold reads served from
this list. It is busted on every list-return / tab-return (where data may have
changed since populate), on 🔄 Обновить, on reassignment, and by the short TTL.
"""

from __future__ import annotations

from collections.abc import Callable

from cachetools import TTLCache

from apps.potential.models.list_page import CandidateRow

_DEFAULT_MAXSIZE = 2_000
_DEFAULT_TTL_SECONDS = 15


class ListRowCache:
    __slots__ = ("_cache",)

    def __init__(
        self,
        *,
        maxsize: int = _DEFAULT_MAXSIZE,
        ttl: int = _DEFAULT_TTL_SECONDS,
        timer: Callable[[], float] | None = None,
    ) -> None:
        # `timer` overrides the default monotonic clock — only tests pass it, to
        # drive TTL expiry deterministically without sleeping.
        self._cache: TTLCache[int, list[CandidateRow]] = (
            TTLCache(maxsize=maxsize, ttl=ttl, timer=timer)
            if timer is not None
            else TTLCache(maxsize=maxsize, ttl=ttl)
        )

    def get(self, telegram_id: int) -> list[CandidateRow] | None:
        # The stored list is returned by reference (not copied). Callers that
        # sort / mutate it MUST copy first (`list(...)`) — an in-place mutation
        # would corrupt the cached order for the rest of the TTL window. Element
        # mutation is safe (CandidateRow is frozen); only list-order is shared.
        return self._cache.get(telegram_id)

    def set(self, telegram_id: int, rows: list[CandidateRow]) -> None:
        # Stored by reference — see `get`: the caller keeps ownership and must
        # not mutate `rows` in place after handing it off.
        self._cache[telegram_id] = rows

    def invalidate(self, telegram_id: int) -> None:
        self._cache.pop(telegram_id, None)
