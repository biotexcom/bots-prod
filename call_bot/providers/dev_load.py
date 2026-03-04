"""Dev load DI provider — APP scope."""

from dishka import Provider, Scope, provide

from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.dev_load import DevLoadService
from supabase import AsyncClient


class DevLoadProvider(Provider):
    """APP scope: DevLoadService.

    Creates repository instances directly from AsyncClient (APP scope)
    to avoid scope mismatch with REQUEST-scoped providers.
    """

    @provide(scope=Scope.APP)
    def dev_load(self, client: AsyncClient) -> DevLoadService:
        """DevLoadService — protocol-based deps, repos from APP-scoped client."""
        contact_repo = ContactRepository(client)
        manager_repo = ManagerRepository(client)
        return DevLoadService(
            manager_writer=manager_repo,
            manager_deleter=manager_repo,
            contact_deleter=contact_repo,
        )
