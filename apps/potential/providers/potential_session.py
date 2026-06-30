"""PotentialSessionProvider — APP-scoped RedisPotentialSession."""

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from apps.potential.repositories.redis_potential_session import RedisPotentialSession


class PotentialSessionProvider(Provider):
    @provide(scope=Scope.APP)
    def session(self, redis: Redis) -> RedisPotentialSession:
        return RedisPotentialSession(redis)
