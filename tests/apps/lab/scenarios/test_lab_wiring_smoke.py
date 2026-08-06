"""Smoke: lab providers are in main's container assembly + lab features discover."""

from unittest.mock import AsyncMock

import asyncpg
import pytest
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.lab.features import auto_discover as discover_lab_features
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.lab.services.send_service import SendService
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.core.config import LabBindingConfig, Settings
from libs.files.capture import FileCaptureService
from libs.llm.engine.document_reader import DocumentReaderService
from libs.providers import get_libs_providers
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.delivered_refs import DeliveredRefsProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.link_tokens import LinkTokenProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.observer_proposals import ObserverProposalsProvider
from libs.providers.rooms import RoomsProvider
from libs.providers.topic_turns import TopicTurnsProvider
from libs.vision.prefetch import VisionPrefetchService

# testing.md §19: a hung await must not wedge the xdist worker.
pytestmark = [pytest.mark.timeout(30)]


class _Infra(Provider):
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
    def document_reader(self) -> DocumentReaderService:
        # lab-one §4.13: the intake's live-read fallback. The real one builds a
        # Gemini client that fail-fasts on empty creds, so the boundary is mocked.
        return AsyncMock(spec=DocumentReaderService)

    @provide(scope=Scope.APP)
    def vision_prefetch(self) -> VisionPrefetchService:
        # lab-one §4.11: the intake service takes the prefetch registry. The
        # real one hangs off the whole vision stack (a live Gemini client that
        # fail-fasts on empty creds) — this test proves the LAB graph, so the
        # boundary is mocked like every other external.
        return AsyncMock(spec=VisionPrefetchService)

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
    def pool(self) -> asyncpg.Pool:
        return AsyncMock(spec=asyncpg.Pool)

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        return AsyncMock(spec=FileCaptureService)


async def test_lab_providers_resolve_in_container(settings: Settings) -> None:
    bound = settings.model_copy(
        update={
            "lab": LabBindingConfig(
                lab_id=7,
                name="Lab",
                group_id=-100123,
            )
        }
    )
    # _Infra overrides the four infra deps that get_libs_providers would build
    # for real; lab providers ride on top.
    container = make_async_container(
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _Infra(bound),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _Infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from _Infra)
        ObserverProposalsProvider(),  # lab-one: the sweep predicate's relay side
        TopicTurnsProvider(),  # ф5а conductor (setup registers the lab runner)
        LabSinkProvider(),
        # T35: LabProvider.room_mirror composes the room feed, and a
        # libs provider is never auto-discovered (DI §6).
        RoomsProvider(),
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook  # C-Exec-4
        *get_lab_providers(),
    )
    try:
        async with container() as rc:
            assert isinstance(await rc.get(SendService), SendService)
    finally:
        await container.close()


async def test_discover_lab_features_returns_board_router(settings: Settings) -> None:
    bound = settings.model_copy(
        update={
            "lab": LabBindingConfig(
                lab_id=7,
                name="Lab",
                group_id=-100123,
            )
        }
    )
    container = make_async_container(
        RoomsProvider(),  # T35: room_mirror composes the feed + the translator
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _Infra(bound),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _Infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from _Infra)
        ObserverProposalsProvider(),  # lab-one: the sweep predicate's relay side
        TopicTurnsProvider(),  # ф5а conductor (setup registers the lab runner)
        LabSinkProvider(),
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook  # C-Exec-4
        *get_lab_providers(),
    )
    try:
        routers = await discover_lab_features(container)
        # 1d Task 15: the Q&A composer joins the board — board FIRST so its
        # callbacks/files win first-match (PRIORITY).
        assert [r.name for r in routers] == ["lab_rooms", "lab_board", "lab_dialog"]
    finally:
        await container.close()


def test_libs_providers_present() -> None:
    # sanity: libs providers list is non-empty (main assembles lab alongside it).
    assert get_libs_providers()
