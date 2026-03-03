"""Storage DI provider — BaseStorage for FSM cleanup operations."""

from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import Provider, Scope, provide

from call_bot.config import get_settings


class StorageProvider(Provider):
    """APP scope: BaseStorage for direct FSM manipulation."""

    scope = Scope.APP

    @provide
    def storage(self) -> BaseStorage:
        """RedisStorage with destiny support for aiogram-dialog keys."""
        return RedisStorage.from_url(
            get_settings().redis_url,
            key_builder=DefaultKeyBuilder(with_destiny=True),
        )
