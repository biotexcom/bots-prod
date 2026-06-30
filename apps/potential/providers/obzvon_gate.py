"""ObzvonGateProvider — exposes the gate as the libs ObzvonGateReader.

The gate lives in potential/ (it owns track-state folding) and is consumed by
call_bot ONLY through the libs Protocol (no call_bot → potential import).
"""

from dishka import AnyOf, Provider, Scope, provide
from redis.asyncio import Redis

from apps.potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from apps.potential.repositories.redis_obzvon_lock import RedisObzvonLock
from apps.potential.services.obzvon_gate_service import ObzvonGateService
from libs.repositories.protocols import ObzvonGateReader


class ObzvonGateProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def lock_store(self, redis: Redis) -> RedisObzvonLock:
        return RedisObzvonLock(redis)

    @provide(scope=Scope.REQUEST)
    def gate(
        self,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        lock_store: RedisObzvonLock,
    ) -> AnyOf[ObzvonGateService, ObzvonGateReader]:
        return ObzvonGateService(reader=reader, events=events, lock_store=lock_store)
