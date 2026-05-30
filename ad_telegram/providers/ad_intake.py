"""Dishka wiring for ad intake (APP scope — all stateless)."""

from __future__ import annotations

import asyncpg
import redis.asyncio as redis
from dishka import AnyOf, Provider, Scope, provide

from ad_telegram.repositories.ad_intake_repo import AdIntakeRepository
from ad_telegram.repositories.redis_ad_session import RedisAdSession
from ad_telegram.services.intake_service import IntakeService
from ad_telegram.services.protocols import AdIntakeRepo


class AdIntakeProvider(Provider):
    @provide(scope=Scope.APP)
    def repo(self, pool: asyncpg.Pool) -> AnyOf[AdIntakeRepository, AdIntakeRepo]:
        return AdIntakeRepository(pool)

    @provide(scope=Scope.APP)
    def session(self, r: redis.Redis) -> RedisAdSession:
        return RedisAdSession(r)

    @provide(scope=Scope.APP)
    def intake_service(self, repo: AdIntakeRepo) -> IntakeService:
        return IntakeService(repo)
