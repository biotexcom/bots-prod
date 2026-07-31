"""Shared E2E harness — boots the production Dispatcher against MockTelegramBot.

Both `tests/potential/scenarios/conftest.py` and `tests/call_bot/scenarios/
conftest.py` build their `e2e_bot` fixture from `build_e2e_bot` here, so the
real outer middleware (FSM, lang, throttle, content-filter) runs and only the
external boundaries (Pool, Bot, Redis, Storage, Settings, Normalizer,
httpx/Unitalk) are overridden. Internal services + repos stay real.

Lives under `tests/mock_server/` per testing.md §17 (shared test infra at root
/ mock_server, not duplicated per feature dir).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import httpx
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka as setup_dishka_aiogram
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.call_bot.features import auto_discover as auto_discover_call_bot
from apps.call_bot.providers import get_all_providers as get_call_bot_providers
from apps.call_bot.services.protocols import (
    CallHistoryReader,
    CallInitiator,
    QATabHandler,
)
from apps.call_bot.services.unitalk_service import UnitalkService
from apps.doctor.features import auto_discover as auto_discover_doctor
from apps.doctor.providers import get_all_providers as get_doctor_providers
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.potential.adapters.lab_sink import EventCandidateLabSink
from apps.potential.features import auto_discover as auto_discover_potential
from apps.potential.providers import get_all_providers as get_potential_providers
from apps.potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)
from apps.potential.services.mirror import MirrorService
from apps.qa.features import auto_discover as auto_discover_qa
from apps.qa.providers import get_all_providers as get_qa_providers
from apps.qa.repositories.redis_qa_session import RedisQASession
from apps.qa.services.qa_tab_service import QATabService
from libs.core.config import Settings
from libs.files.capture import FileCaptureService
from libs.lab_link import CandidateLabSink
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.models.enums import Surface
from libs.providers import get_libs_providers
from libs.vision.prefetch import VisionPrefetchService
from main import create_dp
from tests.mock_server import MockTelegramBot

# Provider classes whose @provide methods the harness overrides.
_OVERRIDDEN_PROVIDER_CLASSES = frozenset(
    {
        "InfraProvider",  # Settings, Pool, Bot, Redis
        "StorageProvider",  # RedisStorage / BaseStorage
        "UnitalkProvider",  # httpx.AsyncClient, UnitalkService
        "NormalizerProvider",
        "TreatmentNormalizerProvider",
        "QAProvider",  # ClaudeProcessManager must never spawn a real `claude`
        # ф4: the real sink fires a doctor dispatch f&f on every analyses_collected;
        # no e2e_bot test seeds a doctor registry, so that background dispatch would
        # fail + race. Override it to a dispatch-less sink (the doctor conveyor E2E
        # lives in tests/apps/doctor/scenarios/ with its own container).
        "LabSinkProvider",
    }
)


def _filter_providers(providers: list[Provider]) -> list[Provider]:
    """Drop providers the harness overrides in the test container."""
    return [
        p for p in providers if type(p).__name__ not in _OVERRIDDEN_PROVIDER_CLASSES
    ]


class E2ETestProvider(Provider):
    """Override ONLY external services — keep all internal services real."""

    scope = Scope.APP

    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        bot: Bot,
        redis: FakeRedis,
        settings: Settings,
        unitalk_mock: AsyncMock,
    ) -> None:
        super().__init__()
        self._pool = pool
        self._bot = bot
        self._redis = redis
        self._settings = settings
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
        return self._redis

    @provide(scope=Scope.APP)
    def storage(self) -> AnyOf[RedisStorage, BaseStorage]:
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
    def lab_sink(self, pool: asyncpg.Pool, mirror: MirrorService) -> CandidateLabSink:
        # ф4: dispatch-less sink — e2e_bot never exercises the doctor conveyor.
        # fix-3 §4.8: the MIRROR stays real, so a lab-side write repaints the
        # manager's open card through the container (test_mirror_repaint_e2e).
        return EventCandidateLabSink(pool, mirror=mirror)

    @provide(scope=Scope.APP)
    def unitalk_service(
        self,
    ) -> AnyOf[UnitalkService, CallInitiator, CallHistoryReader]:
        return self._unitalk_mock

    @provide(scope=Scope.APP)
    def normalizer_pm(self, recorder: DialogRecorder) -> NormalizerProcessManager:
        # ф2: a REAL recorder (over the test pool) so the frame opens/closes real
        # brain_dialogs rows even though send() is mocked — the engine turns are
        # absent BY DESIGN (mocked send); the frame-side row is what E2E pins.
        pm = AsyncMock(spec=NormalizerProcessManager)
        pm.recorder = recorder
        pm.surface = Surface.MANAGER_ANALYSES
        # vision-speed §4.10: the producer's preamble decision reads the session
        # POINTER (a property — spec'ing leaves it a plain attribute). None =
        # «no turn of this dialog has succeeded yet» → the full first-turn
        # preamble, which is what every E2E scenario expects.
        pm.session_store = MagicMock()
        pm.session_store.get_pointer = AsyncMock(return_value=None)
        return pm

    @provide(scope=Scope.APP)
    def treatment_normalizer_pm(
        self, recorder: DialogRecorder
    ) -> TreatmentNormalizerProcessManager:
        pm = AsyncMock(spec=TreatmentNormalizerProcessManager)
        pm.recorder = recorder
        pm.surface = Surface.TREATMENT
        return pm

    @provide(scope=Scope.APP)
    def file_capture(self) -> FileCaptureService:
        # External boundary (GCS + files table wiring) — mocked like the other
        # boundaries (testing.md §18); the 1c producer dialog injects it.
        return AsyncMock(spec=FileCaptureService)

    @provide(scope=Scope.APP)
    def vision_prefetch(self) -> VisionPrefetchService:
        # vision-speed §4.6: the capture-time eye is an external boundary here —
        # the REAL provider builds a Gemini client (fail-fast on creds) and its
        # `start` would fire a live read from a test. `start` is sync
        # fire-and-forget, so a MagicMock records the dispatch.
        return MagicMock(spec=VisionPrefetchService)

    @provide(scope=Scope.APP)
    def qa_process_manager(self, recorder: DialogRecorder) -> ClaudeProcessManager:
        # Tests install a fake `send` stream; stop_background is sync in prod —
        # a plain MagicMock avoids un-awaited-coroutine warnings from
        # leave_claude_surface's entry/exit catch-alls.
        pm = AsyncMock(spec=ClaudeProcessManager)
        pm.stop_background = MagicMock()
        # ф2: QA has no frame (no capture_meta) so the recorder is only touched by
        # leave_claude_surface's close_for — a real one makes that a clean no-op.
        pm.recorder = recorder
        pm.surface = Surface.QA
        return pm

    @provide(scope=Scope.APP)
    def qa_session(self) -> RedisQASession:
        return RedisQASession(self._redis)

    @provide(scope=Scope.APP)
    def qa_tab_service(
        self,
        process_manager: ClaudeProcessManager,
        qa_session: RedisQASession,
    ) -> AnyOf[QATabService, QATabHandler]:
        return QATabService(
            process_manager=process_manager,
            qa_session=qa_session,
        )


def make_unitalk_mock() -> AsyncMock:
    mock = AsyncMock(spec=UnitalkService)
    mock.direct_call.return_value = None  # success no-op
    mock.get_call_history.return_value = []
    return mock


async def build_e2e_bot(
    test_pool: asyncpg.Pool, settings: Settings, language_code: str = "ru"
) -> AsyncIterator[MockTelegramBot]:
    """Boot a real Dispatcher + Dishka container against MockTelegramBot.

    Caller owns DB migrations + cleanup. Function-scoped — DO NOT promote to
    session (AsyncMock state would leak across tests).
    """
    redis: FakeRedis = FakeRedis(server=FakeServer(), decode_responses=True)
    unitalk_mock = make_unitalk_mock()

    async with MockTelegramBot(
        None,  # type: ignore[arg-type]
        user_id=70_007,
        language_code=language_code,
    ) as mock_bot:
        provider = E2ETestProvider(
            pool=test_pool,
            bot=mock_bot.bot,
            redis=redis,
            settings=settings,
            unitalk_mock=unitalk_mock,
        )
        container = make_async_container(
            *_filter_providers(get_libs_providers()),
            *_filter_providers(get_call_bot_providers()),
            *_filter_providers(get_potential_providers()),
            # 1c: the producer's send_to_lab tool dispatches through the REAL
            # lab SendService (LabDispatcher adapter) — lab providers included.
            *_filter_providers(get_lab_providers()),
            *_filter_providers(get_doctor_providers()),
            *_filter_providers(get_qa_providers()),
            provider,
        )
        try:
            storage: BaseStorage = await container.get(BaseStorage)
            dp = create_dp(storage=storage)
            dp["dishka_container"] = container
            mock_bot.dispatcher = dp

            for r in await auto_discover_call_bot(
                container, content_mw=dp.get("content_filter_mw")
            ):
                dp.include_router(r)
            # qa BEFORE potential: the assistant is the UNIVERSAL surface (all
            # roles), so the owner's qa callbacks must reach it before the
            # trainee-only potential router denies-and-swallows them (mirrors
            # main.py).
            for r in await auto_discover_qa(
                container, content_mw=dp.get("content_filter_mw")
            ):
                dp.include_router(r)
            for r in await auto_discover_potential(
                container, content_mw=dp.get("content_filter_mw")
            ):
                dp.include_router(r)
            for r in await auto_discover_doctor(
                container, content_mw=dp.get("content_filter_mw")
            ):
                dp.include_router(r)
            setup_dishka_aiogram(container=container, router=dp, auto_inject=True)

            mock_bot._unitalk_mock = unitalk_mock  # type: ignore[attr-defined]
            mock_bot._redis = redis  # type: ignore[attr-defined]

            yield mock_bot
        finally:
            await container.close()
            await redis.aclose()
