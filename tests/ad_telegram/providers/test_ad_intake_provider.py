"""The AdIntake provider resolves the service + session from a container."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import redis.asyncio as redis
from dishka import Provider, Scope, make_async_container, provide

from ad_telegram.providers.ad_intake import AdIntakeProvider
from ad_telegram.repositories.redis_ad_session import RedisAdSession
from ad_telegram.services.intake_service import IntakeService


class _InfraStub(Provider):
    scope = Scope.APP

    @provide
    def pool(self) -> asyncpg.Pool:
        return MagicMock(spec=asyncpg.Pool)

    @provide
    def redis(self) -> redis.Redis:
        return AsyncMock(spec=redis.Redis)


@pytest.mark.asyncio
async def test_resolves_service_and_session() -> None:
    container = make_async_container(_InfraStub(), AdIntakeProvider())
    try:
        assert isinstance(await container.get(IntakeService), IntakeService)
        assert isinstance(await container.get(RedisAdSession), RedisAdSession)
    finally:
        await container.close()
