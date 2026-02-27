"""Manager DI provider — repository + protocol alias."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.protocols import ManagerReader
from supabase import AsyncClient


class ManagerProvider(Provider):
    """REQUEST scope: ManagerRepository exposed as ManagerReader."""

    scope = Scope.REQUEST

    @provide
    def manager_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[ManagerRepository, ManagerReader]:
        """Create ManagerRepository, exposed as both concrete and protocol."""
        return ManagerRepository(client)
