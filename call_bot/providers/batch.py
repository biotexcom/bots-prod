"""Batch DI provider — BatchService."""

from dishka import Provider, Scope, provide

from call_bot.services.batch_service import BatchService


class BatchProvider(Provider):
    """REQUEST scope: BatchService."""

    scope = Scope.REQUEST
    batch_service = provide(BatchService)
