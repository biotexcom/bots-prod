"""ListRowCache: hit, miss, invalidate, isolation per trainee."""

from __future__ import annotations

from typing import cast

from potential.models.list_page import CandidateRow
from potential.services.list_cache import ListRowCache


def _rows(*labels: str) -> list[CandidateRow]:
    # Opaque sentinels — the cache treats rows as a black-box list payload.
    return cast(list[CandidateRow], list(labels))


def test_set_then_get_is_a_hit() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    cache.set(7, _rows("row-a", "row-b"))
    assert cache.get(7) == _rows("row-a", "row-b")


def test_miss_returns_none() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    assert cache.get(7) is None


def test_invalidate_drops_entry() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    cache.set(7, _rows("row"))
    cache.invalidate(7)
    assert cache.get(7) is None


def test_invalidate_missing_is_noop() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    cache.invalidate(7)  # no entry — must not raise
    assert cache.get(7) is None


def test_per_trainee_isolation() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    cache.set(7, _rows("a"))
    cache.set(8, _rows("b"))
    cache.invalidate(7)
    assert cache.get(7) is None
    assert cache.get(8) == _rows("b")
