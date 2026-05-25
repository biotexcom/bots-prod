"""DI provider for ReassignService."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.manager_repo import ManagerRepository
from potential.services.protocols import ContactReassigner
from potential.services.reassign_service import ReassignService


class ReassignServiceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def reassign_service(
        self,
        pool: asyncpg.Pool,
        manager_repo: ManagerRepository,
    ) -> AnyOf[ReassignService, ContactReassigner]:
        return ReassignService(pool, manager_repo)
