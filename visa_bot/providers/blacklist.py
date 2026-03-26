"""Blacklist DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from supabase import AsyncClient
from visa_bot.repositories.blacklist_repo import BlacklistRepository
from visa_bot.repositories.protocols import BlacklistReader, BlacklistWriter


class BlacklistProvider(Provider):
    """BlacklistRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def blacklist_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[BlacklistRepository, BlacklistReader, BlacklistWriter]:
        return BlacklistRepository(client)
