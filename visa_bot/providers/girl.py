"""Girl DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from supabase import AsyncClient
from visa_bot.repositories.girl_repo import GirlRepository
from visa_bot.repositories.protocols import GirlByIdReader, GirlListReader, GirlWriter


class GirlProvider(Provider):
    """GirlRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def girl_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[GirlRepository, GirlByIdReader, GirlListReader, GirlWriter]:
        return GirlRepository(client)
