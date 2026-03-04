"""Storage DI provider — BaseStorage for FSM cleanup operations."""

from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import Provider, Scope, provide

from call_bot.config import Settings


class StorageProvider(Provider):
    """APP scope: BaseStorage for direct FSM manipulation."""

    scope = Scope.APP

    @provide
    def storage(self, settings: Settings) -> BaseStorage:
        """RedisStorage with destiny support for aiogram-dialog keys."""
        return RedisStorage.from_url(
            settings.redis_url,
            key_builder=DefaultKeyBuilder(with_destiny=True),
        )
