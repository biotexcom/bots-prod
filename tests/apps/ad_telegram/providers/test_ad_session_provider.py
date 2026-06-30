"""AdSessionProvider resolves the Redis ad-form session."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import redis.asyncio as redis
from dishka import Provider, Scope, make_async_container, provide

from apps.ad_telegram.providers.ad_intake import AdSessionProvider
from apps.ad_telegram.repositories.redis_ad_session import RedisAdSession


class _RedisStub(Provider):
    scope = Scope.APP

    @provide
    def redis(self) -> redis.Redis:
        return AsyncMock(spec=redis.Redis)


@pytest.mark.asyncio
async def test_resolves_session() -> None:
    container = make_async_container(_RedisStub(), AdSessionProvider())
    try:
        assert isinstance(await container.get(RedisAdSession), RedisAdSession)
    finally:
        await container.close()
