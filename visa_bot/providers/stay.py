"""Stay DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from supabase import AsyncClient
from visa_bot.repositories.protocols import StayListReader, StayWriter
from visa_bot.repositories.stay_repo import StayRepository


class StayProvider(Provider):
    """StayRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def stay_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[StayRepository, StayListReader, StayWriter]:
        return StayRepository(client)
