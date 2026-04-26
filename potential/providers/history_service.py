"""HistoryServiceProvider — REQUEST-scoped, AnyOf[Service, HistoryFetcher]."""

from dishka import AnyOf, Provider, Scope, provide

from libs.repositories.protocols import ManagerListReader
from potential.services.history_service import HistoryService
from potential.services.protocols import CardFetcher, HistoryFetcher


class HistoryServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        card: CardFetcher,
        managers: ManagerListReader,
    ) -> AnyOf[HistoryService, HistoryFetcher]:
        return HistoryService(card=card, managers=managers)
