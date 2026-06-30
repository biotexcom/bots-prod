"""DI provider for RedisCallState."""

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from apps.call_bot.repositories.redis_call_state import RedisCallState


class CallStateProvider(Provider):
    """APP scope: RedisCallState backed by shared Redis."""

    @provide(scope=Scope.APP)
    def call_state(self, redis: Redis) -> RedisCallState:
        return RedisCallState(redis)
