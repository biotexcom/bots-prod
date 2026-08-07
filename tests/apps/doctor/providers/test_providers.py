"""Doctor providers resolve the dispatcher + services from a container (ф4 T11).

Guards GraphMissingFactoryError — the conduit-1b C3b lesson: a container that
cannot build the DoctorDispatcher must red HERE, at build, not at first dispatch.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.doctor.providers import get_all_providers as get_doctor_providers
from apps.doctor.services.board_service import DoctorBoardService
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.potential.providers.doctor_dispatch import DoctorDispatchProvider
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from libs.core.config import Settings
from libs.doctor_link import CandidateDoctorSink, CaseHistoryReader, DoctorDispatcher
from libs.files.capture import FileCaptureService
from libs.lab_link import LabDispatcher
from libs.llm.engine.document_reader import DocumentReaderService
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.delivered_refs import DeliveredRefsProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.link_tokens import LinkTokenProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.observer_proposals import ObserverProposalsProvider
from libs.providers.rooms import RoomsProvider
from libs.providers.topic_turns import TopicTurnsProvider
from libs.repositories.protocols import ContactByIdReader, ManagerAuthChecker
from libs.storage.blob import BlobStore
from libs.vision.prefetch import VisionPrefetchService

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


class _TestInfra(Provider):
    @provide(scope=Scope.APP)
    def document_reader(self) -> DocumentReaderService:
        # lab-one §4.13: the intake's live-read fallback. The real one builds a
        # Gemini client that fail-fasts on empty creds, so the boundary is mocked.
        return AsyncMock(spec=DocumentReaderService)

    @provide(scope=Scope.APP)
    def vision_prefetch(self) -> VisionPrefetchService:
        # lab-one §4.11: LabIntakeProvider takes the prefetch registry; the real
        # one hangs off the whole vision stack, so the boundary is mocked here
        # exactly like every other external in this container.
        return AsyncMock(spec=VisionPrefetchService)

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
    def bot(self) -> Bot:
        return AsyncMock(spec=Bot)

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        p = AsyncMock(spec=asyncpg.Pool)
        p.fetch.return_value = []  # empty registry snapshot at boot
        return p

    @provide(scope=Scope.APP)
    def blob(self) -> BlobStore:
        return AsyncMock(spec=BlobStore)

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        return AsyncMock(spec=FileCaptureService)

    @provide(scope=Scope.APP)
    def checker(self) -> ManagerAuthChecker:
        checker = AsyncMock(spec=ManagerAuthChecker)
        checker.get_by_telegram_id.return_value = None
        return checker

    @provide(scope=Scope.APP)
    def history(self) -> CaseHistoryReader:
        return AsyncMock(spec=CaseHistoryReader)


class _RelaySeamsStub(Provider):
    """f7: DoctorDialogProvider.relay_executor adds graph edges (sink, lab
    dispatcher, contact reader) this container does not exercise — stubs keep
    dishka's whole-graph validation green."""

    @provide(scope=Scope.APP)
    def doctor_sink(self) -> CandidateDoctorSink:
        return AsyncMock(spec=CandidateDoctorSink)

    @provide(scope=Scope.APP)
    def lab_dispatcher(self) -> LabDispatcher:
        return AsyncMock(spec=LabDispatcher)

    @provide(scope=Scope.APP)
    def contact_reader(self) -> ContactByIdReader:
        return AsyncMock(spec=ContactByIdReader)


async def test_container_resolves_doctor_dispatcher(settings: Settings) -> None:
    container = make_async_container(
        LinkTokenProvider(),  # change 17: the sinks post the thread
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _TestInfra(settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),
        LabSinkProvider(),
        # T35: LabProvider.room_mirror composes the room feed, and a
        # libs provider is never auto-discovered (DI §6).
        RoomsProvider(),
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook
        DoctorDispatchProvider(),  # ф4: the sink's dispatch-service dep
        *get_lab_providers(),
        ObserverProposalsProvider(),  # f7 dialog-service dep (Pool from infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from infra)
        TopicTurnsProvider(),  # f8c: lab intake glance-fork conductor (get_all)
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )
    try:
        dispatcher = await container.get(DoctorDispatcher)
        assert dispatcher is not None
        board = await container.get(DoctorBoardService)
        assert isinstance(board, DoctorBoardService)
    finally:
        await container.close()
