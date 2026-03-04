"""Dev bootstrap DI provider — APP scope."""

from dishka import Provider, Scope, provide

from call_bot.services.dev_bootstrap import DevBootstrapService
from supabase import AsyncClient


class DevBootstrapProvider(Provider):
    """APP scope: DevBootstrapService."""

    @provide(scope=Scope.APP)
    def dev_bootstrap(self, client: AsyncClient) -> DevBootstrapService:
        """DevBootstrapService — reuses Supabase client from InfraProvider."""
        return DevBootstrapService(client)
