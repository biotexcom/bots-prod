"""Shared E2E fixtures for Phase S8 scenarios.

Per `python-testing-strategies` SKILL §"conftest Layering" — fixtures live
in conftest, not a sibling helpers module. Inherits `cleanup_pg`, `test_pool`
from root `tests/conftest.py`.

Architecture per Skill #2/#3 diff in the Phase S8 plan:
- `e2e_bot` boots a REAL aiogram Dispatcher via production `create_dp`
  (gives FSMStrategy.USER_IN_TOPIC, CallbackAnswerMiddleware(pre=True),
  ThrottleMiddleware, all global outer-middleware) wired against a
  MockTelegramBot (FakeTelegramServer + tracker + chat state).
- `_S8TestProvider` overrides ONLY external boundaries (Pool, Bot, Redis,
  Storage, Settings, LLMNormalizer, httpx.AsyncClient for Unitalk).
  Internal services + repos stay real.
- function scope (PM-S8-19): per-test fresh AsyncMock so call counts
  don't leak across tests.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

import asyncpg
import httpx
import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka as setup_dishka_aiogram
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from call_bot.features import auto_discover as auto_discover_call_bot
from call_bot.providers import get_all_providers as get_call_bot_providers
from call_bot.services.protocols import CallHistoryReader, CallInitiator
from call_bot.services.unitalk_service import UnitalkService
from db.migrate import run_migrations
from libs.config import Settings, get_settings
from libs.providers import get_libs_providers
from main import create_dp
from potential.features import auto_discover as auto_discover_potential
from potential.models.llm import NormalizedResult
from potential.providers import get_all_providers as get_potential_providers
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer
from tests.conftest import create_test_contact_pg, create_test_manager_pg
from tests.mock_server import MockTelegramBot

# Provider classes whose @provide methods we override in _S8TestProvider.
# Filtering happens by class name to avoid heavy imports just for `is`-checks.
_OVERRIDDEN_PROVIDER_CLASSES = frozenset(
    {
        "InfraProvider",  # Settings, Pool, Bot, Redis
        "StorageProvider",  # RedisStorage / BaseStorage
        "UnitalkProvider",  # httpx.AsyncClient, UnitalkService
        "LLMNormalizerProvider",  # LLMNormalizer / GeminiLLMNormalizer
    }
)


def _filter_providers(providers: list[Provider]) -> list[Provider]:
    """Drop providers we override in the test container."""
    return [
        p for p in providers if type(p).__name__ not in _OVERRIDDEN_PROVIDER_CLASSES
    ]


class _S8TestProvider(Provider):
    """Override ONLY external services — keep all internal services real.

    Every overridden dependency is APP-scoped in production per
    `.claude/rules/dependency-injection.md` §1, so this Provider is APP too.
    REQUEST-scoped repos/services consume them through Dishka the normal way.
    """

    scope = Scope.APP

    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        bot: Bot,
        redis: FakeRedis,
        settings: Settings,
        llm_mock: AsyncMock,
        unitalk_mock: AsyncMock,
    ) -> None:
        super().__init__()
        self._pool = pool
        self._bot = bot
        self._redis = redis
        self._settings = settings
        self._llm_mock = llm_mock
        self._unitalk_mock = unitalk_mock

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        return self._pool

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._bot

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        # Yield omitted: lifecycle managed by the e2e_bot fixture's `finally`.
        # Per `redis-patterns` SKILL §"Dishka Test Override".
        return self._redis  # type: ignore[return-value]

    @provide(scope=Scope.APP)
    def storage(self) -> AnyOf[RedisStorage, BaseStorage]:
        # Build RedisStorage on top of the FakeRedis instance — same wiring
        # as production's StorageProvider but bypasses RedisStorage.from_url.
        return RedisStorage(
            redis=self._redis,
            key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
            state_ttl=timedelta(days=7),
            data_ttl=timedelta(days=7),
        )

    @provide(scope=Scope.APP)
    def httpx_client(self) -> httpx.AsyncClient:
        return self._unitalk_mock

    @provide(scope=Scope.APP)
    def unitalk_service(
        self,
    ) -> AnyOf[UnitalkService, CallInitiator, CallHistoryReader]:
        # Stand-alone mock — bypasses the real UnitalkService entirely.
        return self._unitalk_mock

    @provide(scope=Scope.APP)
    def llm_normalizer(self) -> AnyOf[LLMNormalizer, GeminiLLMNormalizer]:
        return self._llm_mock


def _make_llm_mock() -> AsyncMock:
    mock = AsyncMock(spec=GeminiLLMNormalizer)
    canned = NormalizedResult(
        short_ru="канонич. ответ",
        short_uz="kanonik javob",
        full_ru="канонический ответ",
        full_uz="kanonik javob",
        original_lang="ru",
        normalized_by_llm=True,
    )
    mock.normalize_bilingual.return_value = canned
    mock.normalize_short.return_value = canned
    return mock


def _make_unitalk_mock() -> AsyncMock:
    mock = AsyncMock(spec=UnitalkService)
    mock.direct_call.return_value = None  # success no-op
    mock.get_call_history.return_value = []
    return mock


@pytest_asyncio.fixture(loop_scope="session")
async def e2e_bot(
    test_pool: asyncpg.Pool, cleanup_pg: None, settings: Settings
) -> AsyncIterator[MockTelegramBot]:
    """Boot a real Dispatcher + Dishka container against MockTelegramBot.

    PM-S8-19: function-scoped (default). DO NOT promote to session — AsyncMock
    state would leak across tests.
    """
    del cleanup_pg  # ordering dependency only
    await run_migrations(test_pool)

    # Use FakeServer to guarantee per-test isolation (PM-S8-6 + redis-patterns
    # anti-pattern #1: shared state between tests).
    from fakeredis import FakeServer

    redis: FakeRedis = FakeRedis(server=FakeServer(), decode_responses=True)
    llm_mock = _make_llm_mock()
    unitalk_mock = _make_unitalk_mock()

    async with MockTelegramBot(None, user_id=70_007) as mock_bot:  # type: ignore[arg-type]
        # Build container BEFORE Dispatcher — create_dp needs the storage via DI.
        provider = _S8TestProvider(
            pool=test_pool,
            bot=mock_bot.bot,
            redis=redis,
            settings=settings,
            llm_mock=llm_mock,
            unitalk_mock=unitalk_mock,
        )
        container = make_async_container(
            *_filter_providers(get_libs_providers()),
            *_filter_providers(get_call_bot_providers()),
            *_filter_providers(get_potential_providers()),
            provider,
        )
        try:
            storage: BaseStorage = await container.get(BaseStorage)
            # PRODUCTION wiring per telegram-features SKILL §"middleware vs
            # filter hierarchy" — create_dp gives us FSMStrategy.USER_IN_TOPIC,
            # CallbackAnswerMiddleware(pre=True), ThrottleMiddleware, all
            # global outer-middleware in the same order as production.
            dp = create_dp(storage=storage)
            dp["dishka_container"] = container
            mock_bot.dispatcher = dp

            for r in await auto_discover_call_bot(container):
                dp.include_router(r)
            for r in await auto_discover_potential(container):
                dp.include_router(r)
            setup_dishka_aiogram(container=container, router=dp, auto_inject=True)

            # Stash mocks on the bot for scenarios to tweak per test:
            mock_bot._llm_mock = llm_mock  # type: ignore[attr-defined]
            mock_bot._unitalk_mock = unitalk_mock  # type: ignore[attr-defined]
            mock_bot._redis = redis  # type: ignore[attr-defined]

            yield mock_bot
        finally:
            await container.close()
            await redis.aclose()


@pytest_asyncio.fixture(loop_scope="session")
async def seeded_trainee(test_pool: asyncpg.Pool, cleanup_pg: None):  # type: ignore[no-untyped-def]
    """Insert a test trainee with telegram_id=70_007 (matches e2e_bot user_id)."""
    del cleanup_pg
    return await create_test_manager_pg(
        test_pool, telegram_id=70_007, role="trainee", pseudonym="E2E Trainee"
    )


@pytest_asyncio.fixture(loop_scope="session")
async def seeded_contacts_factory(  # type: ignore[no-untyped-def]
    test_pool: asyncpg.Pool,
):
    """Factory: `await seeded_contacts_factory(count=N, **overrides)`."""

    async def _make(count: int = 1, **overrides: Any) -> list[Any]:
        return [
            await create_test_contact_pg(test_pool, **overrides) for _ in range(count)
        ]

    return _make


@pytest.fixture
def settings() -> Settings:
    """Per-test settings (overrides root conftest's session-scoped one)."""
    get_settings.cache_clear()
    return get_settings()
