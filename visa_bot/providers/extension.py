"""Extension DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from supabase import AsyncClient
from visa_bot.repositories.extension_repo import ExtensionRepository
from visa_bot.repositories.protocols import ExtensionReader, ExtensionWriter


class ExtensionProvider(Provider):
    """ExtensionRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def extension_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[ExtensionRepository, ExtensionReader, ExtensionWriter]:
        return ExtensionRepository(client)
