"""DI for the deliveries-map repo (f8b §4.8). APP scope: one repo over the
shared Pool — manually listed in `get_libs_providers()` (DI §6)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
from dishka import Provider, Scope, provide

from libs.flows.delivered_refs import DeliveredRefsRepo


class DeliveredRefsProvider(Provider):
    scope = Scope.APP

    @provide
    async def repo(self, pool: asyncpg.Pool) -> AsyncIterator[DeliveredRefsRepo]:
        yield DeliveredRefsRepo(pool)
