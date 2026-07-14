"""Doctor registry providers — the APP-scope boot snapshot + a REQUEST reader."""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
from dishka import Provider, Scope, provide

from apps.doctor.config import DoctorRegistry
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository


class DoctorRegistryProvider(Provider):
    """Provides the doctor registry snapshot (loaded once at boot)."""

    @provide(scope=Scope.APP)
    async def registry(self, pool: asyncpg.Pool) -> AsyncIterator[DoctorRegistry]:
        # Boot snapshot — seed the tables + restart to refresh (§4.10).
        yield await DoctorRegistryRepository(pool).load()

    @provide(scope=Scope.APP)
    def registry_repo(self, pool: asyncpg.Pool) -> DoctorRegistryRepository:
        # The guard's live nurse lookup runs per callback (T12); ф5 also resolves
        # this repo from the APP PARENT container inside `record_response` (an MCP
        # tool never sees a request container — the MCP1 lesson), so the reader is
        # APP-scoped. It is stateless and pool-only, so the wider scope is free —
        # and a request container still resolves it from its parent.
        return DoctorRegistryRepository(pool)
