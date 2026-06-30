"""APP-scoped ListRowCache provider (Bug #4).

In-memory cache lives for the process lifetime (single worker, main.md). Yield
for the explicit-lifecycle contract (dependency-injection.md §4), though there
is nothing to close.
"""

from __future__ import annotations

from collections.abc import Iterator

from dishka import Provider, Scope, provide

from apps.potential.services.list_cache import ListRowCache


class ListCacheProvider(Provider):
    @provide(scope=Scope.APP)
    def list_row_cache(self) -> Iterator[ListRowCache]:
        yield ListRowCache()
