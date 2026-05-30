"""E2E harness for ad_telegram: real services/repos, real PG, fakeredis.

Boots the production `create_dp` against a `MockTelegramBot`, discovering ONLY
the ad router (the ad flow is the surface under test). The call_bot PROVIDERS
are included so `NotManagerFilter` can resolve `ManagerAuthChecker`; call
ROUTERS are NOT discovered (their handler deps are out of scope here). Only the
external boundaries (Pool, Bot, Redis, Settings, BaseStorage) are overridden —
`IntakeService` / `AdIntakeRepository` / `RedisAdSession` stay REAL.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta

import asyncpg
import pytest_asyncio
import redis.asyncio as redis_async
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka as setup_dishka_aiogram
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from ad_telegram.features import auto_discover as discover_ad
from ad_telegram.providers import get_all_providers as get_ad_providers
from call_bot.providers.manager import ManagerProvider
from db.migrate import run_migrations
from libs.config import Settings, get_settings
from libs.providers import get_libs_providers
from main import create_dp
from tests.mock_server import MockTelegramBot
from tests.potential.scenarios.conftest import _filter_providers


class _AdInfra(Provider):
    scope = Scope.APP

    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        bot: Bot,
        redis: FakeRedis,
        settings: Settings,
    ) -> None:
        super().__init__()
        self._pool = pool
        self._bot = bot
        self._redis = redis
        self._settings = settings

    @provide
    def settings(self) -> Settings:
        return self._settings

    @provide
    def pool(self) -> asyncpg.Pool:
        return self._pool

    @provide
    def bot(self) -> Bot:
        return self._bot

    @provide
    def redis(self) -> redis_async.Redis:
        return self._redis

    @provide
    def storage(self) -> AnyOf[RedisStorage, BaseStorage]:
        return RedisStorage(
            redis=self._redis,
            key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
            state_ttl=timedelta(days=7),
            data_ttl=timedelta(days=7),
        )


@pytest_asyncio.fixture(loop_scope="session")
async def ad_e2e_bot(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> AsyncIterator[MockTelegramBot]:
    del cleanup_pg
    await run_migrations(test_pool)
    get_settings.cache_clear()
    settings = get_settings()
    redis: FakeRedis = FakeRedis(server=FakeServer(), decode_responses=True)
    async with MockTelegramBot(None, user_id=4_242_777) as bot:  # type: ignore[arg-type]
        infra = _AdInfra(
            pool=test_pool, bot=bot.bot, redis=redis, settings=settings
        )
        # ManagerProvider alone supplies ManagerAuthChecker for NotManagerFilter;
        # the rest of the call_bot providers pull in Unitalk/Normalizer deps the
        # ad flow never touches, so we include only what the gate needs.
        container = make_async_container(
            *_filter_providers(get_libs_providers()),
            *get_ad_providers(),
            ManagerProvider(),
            infra,
        )
        try:
            storage: BaseStorage = await container.get(BaseStorage)
            dp = create_dp(storage=storage)
            dp["dishka_container"] = container
            content_mw = dp["content_filter_mw"]
            for r in await discover_ad(container, content_mw):
                dp.include_router(r)
            setup_dishka_aiogram(container=container, router=dp, auto_inject=True)
            bot.dispatcher = dp
            yield bot
        finally:
            await container.close()
            await redis.aclose()
