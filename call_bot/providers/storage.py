"""Storage DI provider — RedisStorage with lifecycle management."""

from collections.abc import AsyncIterable

from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import AnyOf, Provider, Scope, provide
from redis.backoff import ExponentialBackoff
from redis.retry import Retry

from libs.config import Settings


class StorageProvider(Provider):
    """APP scope: RedisStorage with yield-based cleanup."""

    @provide(scope=Scope.APP)
    async def storage(
        self,
        settings: Settings,
    ) -> AsyncIterable[AnyOf[RedisStorage, BaseStorage]]:
        """RedisStorage with destiny support for aiogram-dialog keys."""
        storage = RedisStorage.from_url(
            settings.redis_url,
            key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
            connection_kwargs={
                "max_connections": 20,
                "retry": Retry(ExponentialBackoff(), 2),
                "retry_on_timeout": True,
            },
        )
        yield storage
        await storage.close()
