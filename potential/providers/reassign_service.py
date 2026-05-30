"""DI provider for ReassignService."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from libs.repositories.protocols import ManagerAuthChecker
from potential.services.list_cache import ListRowCache
from potential.services.protocols import ContactReassigner
from potential.services.reassign_service import ReassignService


class ReassignServiceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def reassign_service(
        self,
        pool: asyncpg.Pool,
        manager_repo: ManagerAuthChecker,
        cache: ListRowCache,
    ) -> AnyOf[ReassignService, ContactReassigner]:
        return ReassignService(pool, manager_repo, cache)
