"""Webhook DI provider — Redis client + WebhookResultStore."""

from collections.abc import AsyncIterable

from dishka import AnyOf, Provider, Scope, provide
from redis.asyncio import Redis

from call_bot.config import Settings
from call_bot.services.protocols import (
    WebhookResultConsumer,
    WebhookResultPeeker,
    WebhookResultWriter,
)
from call_bot.services.webhook_result_store import WebhookResultStore


class WebhookProvider(Provider):
    """APP scope: Redis client and WebhookResultStore."""

    @provide(scope=Scope.APP)
    async def redis_client(self, settings: Settings) -> AsyncIterable[Redis]:
        """Redis client for webhook result storage."""
        client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)
        yield client
        await client.aclose()

    @provide(scope=Scope.APP)
    def result_store(
        self,
        redis: Redis,
    ) -> AnyOf[
        WebhookResultStore,
        WebhookResultWriter,
        WebhookResultConsumer,
        WebhookResultPeeker,
    ]:
        """WebhookResultStore backed by Redis."""
        return WebhookResultStore(redis)
