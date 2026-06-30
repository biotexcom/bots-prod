"""Dishka wiring for the Telegram ad form's Redis session (APP scope).

The intake core (IntakeService + AdIntakeRepo) is provided from
libs.providers.ad_intake (E2). This adapter owns only its form session store.
"""

from __future__ import annotations

import redis.asyncio as redis
from dishka import Provider, Scope, provide

from apps.ad_telegram.repositories.redis_ad_session import RedisAdSession


class AdSessionProvider(Provider):
    @provide(scope=Scope.APP)
    def session(self, r: redis.Redis) -> RedisAdSession:
        return RedisAdSession(r)
