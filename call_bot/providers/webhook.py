"""Webhook DI provider — WebhookResultStore (Redis injected from libs)."""

from dishka import AnyOf, Provider, Scope, provide
from redis.asyncio import Redis

from call_bot.services.protocols import WebhookResultConsumer, WebhookResultWriter
from call_bot.services.webhook_result_store import WebhookResultStore


class WebhookProvider(Provider):
    """APP scope: WebhookResultStore backed by shared Redis."""

    @provide(scope=Scope.APP)
    def result_store(
        self,
        redis: Redis,
    ) -> AnyOf[WebhookResultStore, WebhookResultWriter, WebhookResultConsumer]:
        """WebhookResultStore backed by Redis."""
        return WebhookResultStore(redis)
