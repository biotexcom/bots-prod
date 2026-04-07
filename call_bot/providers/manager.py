"""Manager DI provider — asyncpg Pool-based, auto-discovered."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.manager_repo import ManagerRepository
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkDeleter,
    ManagerBulkWriter,
    ManagerListReader,
    ManagerRoleReader,
    ManagerSpreadsheetWriter,
)


class ManagerProvider(Provider):
    """REQUEST scope: ManagerRepository exposed as concrete + protocols."""

    scope = Scope.REQUEST

    @provide
    def manager_repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        ManagerRepository,
        ManagerAuthChecker,
        ManagerRoleReader,
        ManagerListReader,
        ManagerActiveWriter,
        ManagerBulkWriter,
        ManagerBulkDeleter,
        ManagerSpreadsheetWriter,
    ]:
        return ManagerRepository(pool)
