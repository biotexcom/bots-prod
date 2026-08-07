"""E2E harness for the lab board: real services/repos, real PG, fakeredis.

Boots the production `create_dp` against a `MockTelegramBot` in supergroup mode,
discovering ONLY the lab router (the surface under test) plus the call_bot
ManagerProvider (the guard resolves `ManagerAuthChecker`). Settings are
overridden; the lab_partners row binds the mock group/topic and the operator
is whitelisted in lab_partner_operators (1c §4.9). Only external boundaries
(Pool, Bot, Redis, Settings, Storage) are overridden — every lab
service/repository stays real.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from unittest.mock import AsyncMock

import asyncpg
import pytest_asyncio
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka as setup_dishka_aiogram
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.call_bot.providers.manager import ManagerProvider
from apps.lab.features import auto_discover as discover_lab
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.core.config import Settings, get_settings
from libs.providers import get_libs_providers
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.rooms import RoomsProvider
from main import create_dp
from tests.mock_server import MockTelegramBot
from tests.mock_server.e2e_harness import _filter_providers

GROUP_ID = -1001234567890
RU_GROUP_ID = -1001234567891
BOARD_TOPIC_ID = 2
OPERATOR_ID = 70_077
LAB_ID = 7


class _LabInfra(Provider):
    scope = Scope.APP

    def __init__(
        self, *, pool: asyncpg.Pool, bot: Bot, redis: FakeRedis, settings: Settings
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
    def redis(self) -> Redis:
        return self._redis

    @provide
    def storage(self) -> AnyOf[RedisStorage, BaseStorage]:
        return RedisStorage(
            redis=self._redis,
            key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
            state_ttl=timedelta(days=7),
            data_ttl=timedelta(days=7),
        )

    @provide
    def dialog_manager(self) -> LabDialogProcessManager:
        # testing.md §25 — a real `claude` subprocess is NEVER spawned; the real
        # LabDialogProvider is filtered out below (it fails loud on the unset
        # LAB_OPERATOR_PROJECT_PATH anyway).
        return AsyncMock(spec=LabDialogProcessManager)

    @provide
    def doctor_dispatch(self) -> DoctorDispatchService:
        # ф4: the sink now depends on the dispatch trigger; the lab E2E does not
        # exercise the doctor conduit — a mock keeps its graph lab-only.
        return AsyncMock(spec=DoctorDispatchService)


async def _seed_lab_rows(test_pool: asyncpg.Pool, *, rooms: dict[str, int]) -> None:
    """Seed the DB-backed registry rows the scenario container reads at boot.

    1c §4.9: the lab_partners row binds the mock group; T24: a lab is its ROOM
    rows — `rooms` maps language → group id, so one fixture boots the
    pre-two-rooms single-chat shape and another the real PAIR."""
    await test_pool.execute(
        "DELETE FROM call_bot.lab_partner_operators WHERE lab_id = $1", LAB_ID
    )
    await test_pool.execute("DELETE FROM call_bot.lab_partners WHERE id = $1", LAB_ID)
    await test_pool.execute(
        """
        INSERT INTO call_bot.lab_partners
            (id, name, language, group_id)
        OVERRIDING SYSTEM VALUE
        VALUES ($1, 'E2E Lab', 'uz', $2)
        """,
        LAB_ID,
        GROUP_ID,
    )
    await test_pool.execute(
        "DELETE FROM call_bot.rooms WHERE owner_kind = 'lab' AND owner_id = $1",
        LAB_ID,
    )
    for language, group_id in rooms.items():
        await test_pool.execute(
            """
            INSERT INTO call_bot.rooms (owner_kind, owner_id, language, group_id)
            VALUES ('lab', $1, $2, $3)
            """,
            LAB_ID,
            language,
            group_id,
        )
    # Whitelist the operator (1c §4.9 — no managers row for lab operators).
    await test_pool.execute(
        """
        INSERT INTO call_bot.lab_partner_operators (lab_id, telegram_id)
        VALUES ($1, $2)
        """,
        LAB_ID,
        OPERATOR_ID,
    )


@pytest_asyncio.fixture(loop_scope="session")
async def lab_e2e_bot(
    test_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None
) -> AsyncIterator[MockTelegramBot]:
    del cleanup_pg, cleanup_lab
    # Most scenarios exercise the pre-two-rooms single-chat shape — one room.
    await _seed_lab_rows(test_pool, rooms={"uz": GROUP_ID})
    async for bot in _booted_lab_bot(test_pool):
        yield bot


@pytest_asyncio.fixture(loop_scope="session")
async def lab_e2e_bot_two_rooms(
    test_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None
) -> AsyncIterator[MockTelegramBot]:
    """The REAL pair (post-work review): every green board scenario above runs
    one-room, so nothing dispatcher-level proved the twin room gets its copy."""
    del cleanup_pg, cleanup_lab
    await _seed_lab_rows(test_pool, rooms={"uz": GROUP_ID, "ru": RU_GROUP_ID})
    async for bot in _booted_lab_bot(test_pool):
        yield bot


async def _booted_lab_bot(
    test_pool: asyncpg.Pool,
) -> AsyncIterator[MockTelegramBot]:
    get_settings.cache_clear()
    settings = get_settings()
    redis: FakeRedis = FakeRedis(server=FakeServer(), decode_responses=True)
    async with MockTelegramBot(
        None,  # type: ignore[arg-type]
        user_id=OPERATOR_ID,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        infra = _LabInfra(pool=test_pool, bot=bot.bot, redis=redis, settings=settings)
        # LabDialogProvider is dropped — _LabInfra provides the mocked
        # LabDialogProcessManager instead (testing.md §25).
        lab_providers = [
            p for p in get_lab_providers() if type(p).__name__ != "LabDialogProvider"
        ]
        container = make_async_container(
            *_filter_providers(get_libs_providers()),
            *lab_providers,
            LabSinkProvider(),  # C-Exec-4: the sink dep of Send/Intake services
            # T35: LabProvider.room_mirror composes the room feed and the
            # translator, and a libs provider is never auto-discovered (DI §6).
            RoomsProvider(),
            LlmUsageProvider(),
            MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook
            # Change 17: the sink now posts the thread, so its notifier must be
            # in the graph — it is what makes the lab's answer reach a manager.
            ThreadNotifyProvider(),
            PotentialSessionProvider(),
            ManagerProvider(),
            infra,  # provides a mocked DoctorDispatchService (ф4)
        )
        try:
            storage: BaseStorage = await container.get(BaseStorage)
            dp = create_dp(storage=storage)
            dp["dishka_container"] = container
            content_mw = dp["content_filter_mw"]
            for r in await discover_lab(container, content_mw):
                dp.include_router(r)
            setup_dishka_aiogram(container=container, router=dp, auto_inject=True)
            bot.dispatcher = dp
            bot._lab_container = container  # type: ignore[attr-defined]
            yield bot
        finally:
            await container.close()
            await redis.aclose()
