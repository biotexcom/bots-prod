"""Manager DI provider — repository + protocol alias."""

from dishka import AnyOf, Provider, Scope, provide

from libs.repositories.manager_repo import ManagerRepository
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkDeleter,
    ManagerBulkWriter,
    ManagerListReader,
    ManagerRoleReader,
    ManagerSpreadsheetWriter,
)
from supabase import AsyncClient


class ManagerProvider(Provider):
    """REQUEST scope: ManagerRepository exposed as concrete + protocols."""

    scope = Scope.REQUEST

    @provide
    def manager_repo(
        self,
        client: AsyncClient,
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
        """Create ManagerRepository, exposed as all protocol types."""
        return ManagerRepository(client)
