"""Manager DI provider — repository + protocol alias."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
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
    ]:
        """Create ManagerRepository, exposed as all protocol types."""
        return ManagerRepository(client)
