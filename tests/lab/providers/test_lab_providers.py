"""Lab providers resolve the services + registry from a container."""

from unittest.mock import AsyncMock

import asyncpg
from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from lab.providers import get_all_providers
from lab.services.board_service import BoardService
from lab.services.send_service import SendService
from libs.core.config import LabBindingConfig, Settings
from libs.core.lab_registry import LabConfig
from libs.providers.claude_pools import ClaudePoolProvider


class _TestInfra(Provider):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return AsyncMock(spec=Bot)

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        return AsyncMock(spec=asyncpg.Pool)


async def test_container_resolves_lab_services(settings: Settings) -> None:
    bound = settings.model_copy(
        update={
            "lab": LabBindingConfig(
                lab_id=7,
                name="Lab",
                group_id=-100123,
                board_topic_id=2,
                panel="surrogate",
            )
        }
    )
    container = make_async_container(
        _TestInfra(bound), ClaudePoolProvider(), *get_all_providers()
    )
    try:
        registry = await container.get(dict[int, LabConfig])
        assert set(registry) == {7}
        async with container() as rc:
            assert isinstance(await rc.get(SendService), SendService)
            assert isinstance(await rc.get(BoardService), BoardService)
    finally:
        await container.close()
