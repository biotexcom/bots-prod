"""lab board setup() — builds a lab_board router, guarded when a lab is bound."""

from unittest.mock import AsyncMock

import asyncpg
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.lab.features.board import setup
from apps.lab.providers import get_all_providers
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.core.config import Settings
from libs.files.capture import FileCaptureService
from libs.llm.engine.document_reader import DocumentReaderService
from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.delivered_refs import DeliveredRefsProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.link_tokens import LinkTokenProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.observer_proposals import ObserverProposalsProvider
from libs.providers.rooms import RoomsProvider
from libs.providers.topic_turns import TopicTurnsProvider
from libs.vision.prefetch import VisionPrefetchService


class _TestInfra(Provider):
    @provide(scope=Scope.APP)
    def storage(self) -> BaseStorage:
        return MemoryStorage()

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def doctor_dispatch(self) -> DoctorDispatchService:
        # ф4: the sink depends on the dispatch trigger; this lab test does not
        # exercise the doctor conduit — a mock keeps its graph lab-only.
        return AsyncMock(spec=DoctorDispatchService)

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return AsyncMock(spec=Bot)

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def document_reader(self) -> DocumentReaderService:
        # lab-one §4.13: the intake's live-read fallback. The real one builds a
        # Gemini client that fail-fasts on empty creds, so the boundary is mocked.
        return AsyncMock(spec=DocumentReaderService)

    @provide(scope=Scope.APP)
    def vision_prefetch(self) -> VisionPrefetchService:
        # lab-one §4.11: the intake service takes the prefetch registry; the
        # real one hangs off the whole vision stack, so the boundary is mocked.
        return AsyncMock(spec=VisionPrefetchService)

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        return AsyncMock(spec=asyncpg.Pool)

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        return AsyncMock(spec=FileCaptureService)


def _container(settings: Settings) -> AsyncContainer:
    return make_async_container(
        LinkTokenProvider(),  # change 17: the sinks post the thread
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _TestInfra(settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _TestInfra)
        DeliveredRefsProvider(),
        ObserverProposalsProvider(),  # lab-one: the sweep predicate's relay side
        TopicTurnsProvider(),  # f8b deliveries map (Pool from _TestInfra)
        LabSinkProvider(),
        # T35: LabProvider.room_mirror composes the room feed, and a
        # libs provider is never auto-discovered (DI §6).
        RoomsProvider(),
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook  # C-Exec-4
        *get_all_providers(),
    )


async def test_setup_bound_lab_has_guard(settings: Settings) -> None:
    container = _container(settings)
    try:
        # 1c §4.9: DB-backed registry — one lab_partners row via the mocked
        # pool, plus (T24) the room row that binds the lab to a chat.
        pool = await container.get(asyncpg.Pool)
        lab_rows = [
            {
                "id": 7,
                "name": "Lab",
                "address": None,
                "language": "uz",
                "group_id": -100123,
                "is_active": True,
            }
        ]
        room_rows = [
            {
                "id": 10,
                "owner_kind": "lab",
                "owner_id": 7,
                "language": "uz",
                "group_id": -100123,
                "invite_link": None,
                "is_active": True,
            }
        ]

        def _fetch(query: str, *_a: object, **_k: object) -> list[dict[str, object]]:
            if "lab_partners" in query:
                return lab_rows
            return room_rows if "call_bot.rooms" in query else []

        pool.fetch.side_effect = _fetch
        router = await setup(container)
        assert router.name == "lab_board"
        guards = [
            m for m in router.message.outer_middleware if isinstance(m, TopicGroupGuard)
        ]
        assert len(guards) == 1
    finally:
        await container.close()


async def test_setup_unbound_builds_without_guard(settings: Settings) -> None:
    container = _container(settings)
    try:
        pool = await container.get(asyncpg.Pool)
        pool.fetch.return_value = []  # empty lab_partners → unbound bot
        router = await setup(container)
        assert router.name == "lab_board"
        guards = [
            m for m in router.message.outer_middleware if isinstance(m, TopicGroupGuard)
        ]
        assert guards == []
    finally:
        await container.close()
