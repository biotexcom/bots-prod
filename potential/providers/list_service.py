"""REQUEST-scoped ListPageService provider."""

from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from potential.services.list_service import ListPageService
from potential.services.protocols import FilterCountsReader, ListPageFetcher


class ListServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        counts_reader: FilterCountsReader,
    ) -> AnyOf[ListPageService, ListPageFetcher]:
        return ListPageService(
            reader=reader,
            events=events,
            counts_reader=counts_reader,
        )
