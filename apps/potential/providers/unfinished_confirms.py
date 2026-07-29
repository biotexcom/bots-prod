"""UnfinishedConfirmsProvider — the ✅-in-flight trace repo (fix-2 §4.11).

Auto-discovered by `get_all_providers()` — zero edits elsewhere (DI §6).
"""

import asyncpg
from dishka import Provider, Scope, provide

from apps.potential.repositories.unfinished_confirms_repo import (
    UnfinishedConfirmsRepo,
)


class UnfinishedConfirmsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, pool: asyncpg.Pool) -> UnfinishedConfirmsRepo:
        return UnfinishedConfirmsRepo(pool)
