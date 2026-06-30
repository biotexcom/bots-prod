"""REQUEST-scoped ListPageService provider."""

from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from apps.potential.services.list_cache import ListRowCache
from apps.potential.services.list_service import ListPageService
from apps.potential.services.protocols import ListPageFetcher


class ListServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        cache: ListRowCache,
    ) -> AnyOf[ListPageService, ListPageFetcher]:
        return ListPageService(
            reader=reader,
            events=events,
            cache=cache,
        )
