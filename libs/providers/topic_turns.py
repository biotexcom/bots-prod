"""TopicTurnsProvider — APP-scope conductor + queue (ф5а §4.2).

Manual registration in get_libs_providers() (DI §6 — libs providers never
auto-register)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.flows.topic_turns import TopicTurnConductor, TopicTurnQueue


class TopicTurnsProvider(Provider):
    @provide(scope=Scope.APP)
    def queue(self, redis: Redis) -> TopicTurnQueue:
        return TopicTurnQueue(redis)

    @provide(scope=Scope.APP)
    async def conductor(
        self, queue: TopicTurnQueue
    ) -> AsyncIterator[TopicTurnConductor]:
        conductor = TopicTurnConductor(queue)
        yield conductor
        # Timers/locks die with the process BY DESIGN (D2); queued lines
        # survive in Redis — the startup flush re-runs them.
        await conductor.shutdown()
