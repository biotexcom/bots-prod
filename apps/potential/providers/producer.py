"""ProducerProvider — REQUEST-scoped deps of the brain-conducted producer
(1c): passport repo/apply service; Tasks 12/13 add the identity search,
labs reader and the MCP-tool registration import. ONE provider file for the
whole producer family — auto-discovered, zero edits elsewhere."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.services.passport_service import PassportApplyService


class ProducerProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def passport_repo(self, pool: asyncpg.Pool) -> PassportRepository:
        return PassportRepository(pool)

    @provide
    def passport_apply_service(
        self, pool: asyncpg.Pool, repo: PassportRepository
    ) -> PassportApplyService:
        return PassportApplyService(pool, repo)
