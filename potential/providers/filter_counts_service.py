"""FilterCountsServiceProvider — REQUEST-scoped, AnyOf[Service, FilterCountsReader]."""

from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.protocols import (
    ContactActiveIdsReader,
    EventBulkReader,
)
from potential.services.filter_counts_service import FilterCountsService
from potential.services.protocols import FilterCountsReader


class FilterCountsServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        reader: ContactActiveIdsReader,
        events: EventBulkReader,
    ) -> AnyOf[FilterCountsService, FilterCountsReader]:
        return FilterCountsService(reader=reader, events=events)
