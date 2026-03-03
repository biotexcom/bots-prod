"""Batch DI provider — BatchService."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactBatchReader
from call_bot.services.batch_service import BatchService
from call_bot.services.protocols import BatchFetcher


class BatchProvider(Provider):
    """REQUEST scope: BatchService exposed as concrete + protocol."""

    scope = Scope.REQUEST

    @provide
    def batch_service(
        self,
        reader: ContactBatchReader,
    ) -> AnyOf[BatchService, BatchFetcher]:
        """Create BatchService, exposed as both concrete and protocol."""
        return BatchService(reader)
