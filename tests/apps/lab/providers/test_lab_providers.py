"""Lab providers resolve the services + registry from a container."""

from pathlib import Path
from unittest.mock import AsyncMock

import asyncpg
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.doctor.providers import get_all_providers as get_doctor_providers
from apps.lab.config import LabConfig
from apps.lab.providers import get_all_providers
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from apps.potential.providers.doctor_dispatch import DoctorDispatchProvider
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from libs.core.config import Settings
from libs.doctor_link import CandidateDoctorSink, CaseHistoryReader
from libs.files.capture import FileCaptureService
from libs.lab_link import LabDispatcher
from libs.llm.engine.claude_process_manager import DENY_ALL_FS
from libs.llm.engine.document_reader import DocumentReaderService
from libs.models.enums import Surface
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
        # The GCS/files boundary — mocked here (these tests check wiring, not
        # capture). The real chain (BlobStorageProvider/FilesProvider) is
        # exercised by tests/libs/providers/test_conduit_providers.py.
        return AsyncMock(spec=FileCaptureService)

    @provide(scope=Scope.APP)
    def blob(self) -> BlobStore:
        # ф4: the sink now depends on the doctor dispatch → delivery → BlobStore.
        return AsyncMock(spec=BlobStore)

    @provide(scope=Scope.APP)
    def checker(self) -> ManagerAuthChecker:
        # ф5: the doctor providers (auto-discovered into this graph) compose a
        # dialog service over the manager roster — the owner writes in the doctor
        # groups as a named speaker.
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


async def test_group_sender_resolves_at_app_scope(settings: Settings) -> None:
    from libs.telegram.group_sender import GroupSender

    container = make_async_container(
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _TestInfra(settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _TestInfra)
        LabSinkProvider(),
        # T35: LabProvider.room_mirror composes the room feed, and a
        # libs provider is never auto-discovered (DI §6).
        RoomsProvider(),
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook
        *get_all_providers(),
        DoctorDispatchProvider(),
        ObserverProposalsProvider(),  # f7 dialog-service dep (Pool from infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from infra)
        TopicTurnsProvider(),  # f8c: LabIntakeService glance-fork conductor dep
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )
    try:
        sender = await container.get(GroupSender)
        assert isinstance(sender, GroupSender)
    finally:
        await container.close()


async def test_container_resolves_lab_services(settings: Settings) -> None:
    container = make_async_container(
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _TestInfra(settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _TestInfra)
        LabSinkProvider(),
        RoomsProvider(),  # T35: room_mirror composes the feed + the translator
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook  # C-Exec-4
        *get_all_providers(),
        DoctorDispatchProvider(),
        ObserverProposalsProvider(),  # f7 dialog-service dep (Pool from infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from infra)
        TopicTurnsProvider(),  # f8c: LabIntakeService glance-fork conductor dep
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )
    try:
        # 1c §4.9: the registry is DB-backed — one lab_partners row via the
        # mocked pool becomes the LabConfig snapshot.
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

        # T24: a lab is absent from the registry until it has a room row.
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
            # ф4: SendService now transitively pulls the doctor registry (sink →
            # dispatch → registry) — feed lab rows only to the lab_partners query.
            if "lab_partners" in query:
                return lab_rows
            return room_rows if "call_bot.rooms" in query else []

        pool.fetch.side_effect = _fetch
        registry = await container.get(dict[int, LabConfig])
        assert set(registry) == {7}
        assert registry[7].primary_room.group_id == -100123
        async with container() as rc:
            assert isinstance(await rc.get(SendService), SendService)
            assert isinstance(await rc.get(BoardService), BoardService)
    finally:
        await container.close()


async def test_lab_intake_service_resolves_with_its_eye_and_operator(
    settings: Settings,
) -> None:
    # lab-one §4.13: intake no longer constructs a brain of its own — it reads
    # (the eye) and routes in code, and it holds the TOPIC operator only for the
    # all-normal collected summary (§4.14). Resolving the service end-to-end is
    # what proves the whole graph still closes.
    container = make_async_container(
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _TestInfra(settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _TestInfra)
        LabSinkProvider(),
        RoomsProvider(),  # T35: room_mirror composes the feed + the translator
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook  # C-Exec-4
        *get_all_providers(),
        DoctorDispatchProvider(),
        ObserverProposalsProvider(),  # f7 dialog-service dep (Pool from infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from infra)
        TopicTurnsProvider(),  # f8c: LabIntakeService glance-fork conductor dep
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )
    try:
        pool = await container.get(asyncpg.Pool)
        pool.fetch.return_value = []  # registry not under test here
        svc = await container.get(LabIntakeService)
        assert svc._reader is not None  # the eye — the only reader intake has
        assert svc._prefetcher is not None  # the capture-time speculative read
        assert svc._recorder is not None  # ф2 capture (Task 10)
        # §4.14: the TOPIC operator, for the all-normal collected summary only.
        assert svc._dialog is not None
        assert svc._dialog.surface is Surface.LAB_OPERATOR
        assert svc._dialog._system_prompt is not None  # brain injected
        # ф1 Post-work: pinned by EQUALITY — the lab's brain fragments, incl.
        # uzbek-latin (the lab is hard-UZ) and the shared self-report duty.
        assert [Path(c).name for c in svc._dialog._common] == [
            "messaging.md",
            "conductor.md",
            "dialog-output.md",
            "uzbek-latin.md",
            "self-report.md",
        ]
        # The rule's CONTENT reached the prompt, not merely its path.
        assert "Uzbek is written in Latin script" in svc._dialog._system_prompt
    finally:
        await container.close()


async def test_lab_dialog_manager_distinct_key_lab_namespace(
    settings: Settings,
) -> None:
    # 1d C5: the Q&A composer manager is a DISTINCT Dishka key with per-topic
    # session memory (surface "lab") on the LabOperatorPool. lab-one §4.13
    # retired the memory-less intake operator entirely — this is the lab's ONE
    # brain now.
    from apps.lab.providers.dialog import LabDialogProcessManager
    from libs.llm.engine.claude_pool import LabOperatorPool

    container = make_async_container(
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _TestInfra(settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _TestInfra)
        LabSinkProvider(),
        RoomsProvider(),  # T35: room_mirror composes the feed + the translator
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook  # C-Exec-4
        *get_all_providers(),
        DoctorDispatchProvider(),
        ObserverProposalsProvider(),  # f7 dialog-service dep (Pool from infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from infra)
        TopicTurnsProvider(),  # f8c: LabIntakeService glance-fork conductor dep
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )
    try:
        pool = await container.get(asyncpg.Pool)
        pool.fetch.return_value = []
        mgr = await container.get(LabDialogProcessManager)
        assert mgr.session_store is not None
        assert mgr.session_store._surface == "lab"
        assert mgr.recorder is not None  # ф2 wiring drift-lock
        assert mgr.surface is Surface.LAB_OPERATOR
        assert mgr._pool is await container.get(LabOperatorPool)
        assert mgr._disallowed == DENY_ALL_FS
        # ф1 Post-work: equality — dropping messaging.md / conductor.md from THIS
        # tuple used to leave the whole suite green (measured); the composer needs
        # both (it cleans and translates lab↔manager messages). fix-6 post-Execute:
        # + self-report.md — the DIALOG surface wears the self-report belt (the
        # intake operator above stays at four).
        assert [Path(c).name for c in mgr._common] == [
            "messaging.md",
            "conductor.md",
            "dialog-output.md",
            "uzbek-latin.md",
            "self-report.md",
        ]
        svc = await container.get(LabIntakeService)
        # lab-one §4.13: intake HOLDS this very manager now (for the
        # collected summary) — the distinct-key point is that it is the
        # LabDialogProcessManager subclass, not a second intake brain.
        assert svc._dialog is mgr
        assert mgr.session_store is not None  # per-topic memory (surface 'lab')
    finally:
        await container.close()


def test_lab_operator_brain_carries_composer_contract() -> None:
    # 1d Task 23: the composer confirm contract (RU translation rides
    # [[FACTS: {"text_ru": ...}]]) lives in the lab-operator CLAUDE.md;
    # the per-file intake protocol stays untouched.
    from pathlib import Path

    text = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text(encoding="utf-8")
    assert "[[FACTS:" in text
    assert "text_ru" in text
    # T41: `[[CONFIRM]]` is GONE from this brain — the lab's answers post
    # directly and there is no button behind the marker any more.
    assert "[[CONFIRM]]" not in text


async def test_lab_send_watchman_page_state_survives_across_sweeps(
    settings: Settings,
) -> None:
    # F2-01 "page once per stuck row": scheduled_jobs opens a FRESH request
    # context every 2-min tick — the watchman must resolve to ONE long-lived
    # instance (APP scope, the DoctorDispatchProvider precedent) or its _pages
    # de-dup dict resets every sweep and a stuck send pages the error topic
    # every 2 minutes instead of once.
    from apps.lab.services.lab_send_watchman import LabSendWatchmanService

    container = make_async_container(
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _TestInfra(settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),
        LabSinkProvider(),
        RoomsProvider(),  # T35: room_mirror composes the feed + the translator
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook
        *get_all_providers(),
        DoctorDispatchProvider(),
        ObserverProposalsProvider(),
        DeliveredRefsProvider(),
        TopicTurnsProvider(),
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )
    try:
        pool = await container.get(asyncpg.Pool)
        pool.fetch.return_value = []
        async with container() as rc1:
            first = await rc1.get(LabSendWatchmanService)
        async with container() as rc2:
            second = await rc2.get(LabSendWatchmanService)
        assert first is second  # page-once state lives across ticks
    finally:
        await container.close()


def test_the_lab_guard_carries_a_live_self_check() -> None:
    # fix-6 Post-work (test-coverage review): the lab's ONLY seatbelt was
    # deletable from the production factory with zero reds — nothing asserted
    # the wiring, only the guard's own behaviour on hand-built checks.
    from apps.lab.providers.dialog import lab_self_report_guard

    check = lab_self_report_guard()._self_check
    assert check is not None
    # T42: the REPLY is the outgoing message now — `relay_by_confirm` read a
    # marker the brain no longer emits, so it would have blocked every
    # correct reply.
    assert check.relay_by_reply is True
    assert check.relay_tools == frozenset()
    assert not check.selftalk_retry_reason  # Uzbek Latin — no such check
    assert check.alert_event == "lab_self_report_unbacked"
    # And the manager actually mounts these hooks (the operator.py precedent).
    src = Path("apps/lab/providers/dialog.py").read_text()
    assert "hooks=lab_self_report_guard().hooks()" in src
