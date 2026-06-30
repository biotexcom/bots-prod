"""DI provider for RedisTraineeSession."""

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from apps.call_bot.repositories.redis_session import RedisTraineeSession


class TraineeSessionProvider(Provider):
    """APP scope: RedisTraineeSession backed by shared Redis."""

    @provide(scope=Scope.APP)
    def session(self, redis: Redis) -> RedisTraineeSession:
        return RedisTraineeSession(redis)
