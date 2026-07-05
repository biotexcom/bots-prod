"""DI for the 💎 tab badge reader (1d Task 22 / C7). Manual-list provider
(DI §6 — libs providers are never auto-discovered)."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from libs.repositories.unseen_lab_messages import PgUnseenLabCounts, UnseenLabCounts


class UnseenProvider(Provider):
    scope = Scope.APP

    @provide
    def unseen_counts(self, pool: asyncpg.Pool) -> UnseenLabCounts:
        return PgUnseenLabCounts(pool)
