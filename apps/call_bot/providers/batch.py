"""Batch DI provider — BatchService."""

from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import (
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.batch_service import BatchService
from apps.call_bot.services.protocols import BatchFetcher
from libs.repositories.protocols import AdPoolSourcesReader, ManagerRoleReader


class BatchProvider(Provider):
    """REQUEST scope: BatchService exposed as concrete + protocol."""

    scope = Scope.REQUEST

    @provide
    def batch_service(
        self,
        reader: ContactBatchReader,
        assignment_releaser: ContactAssignmentReleaser,
        assignment_fetcher: ContactAssignmentFetcher,
        call_state: RedisCallState,
        manager_reader: ManagerRoleReader,
        ad_pool_reader: AdPoolSourcesReader,
    ) -> AnyOf[BatchService, BatchFetcher]:
        """Create BatchService, exposed as both concrete and protocol."""
        return BatchService(
            reader=reader,
            assignment_releaser=assignment_releaser,
            assignment_fetcher=assignment_fetcher,
            call_state=call_state,
            manager_reader=manager_reader,
            ad_pool_reader=ad_pool_reader,
        )
