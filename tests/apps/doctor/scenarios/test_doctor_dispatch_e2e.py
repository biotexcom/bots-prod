"""ф4 T18 — doctor conveyor dispatch E2E.

Drives the REAL chain (DoctorDispatchService → BoardDoctorDispatcher →
DoctorBoardService + DoctorDeliveryService → GroupSender/TopicService) over real
Postgres; only the Telegram Bot + GCS boundary are mocked. Scene 1 = happy path +
idempotent replay; Scene 2 = registry mis-seed then recovery via the sweep.
"""

from __future__ import annotations

import itertools
from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import AsyncMock

import asyncpg
import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis
from structlog.testing import capture_logs

from apps.doctor.providers import get_all_providers as get_doctor_providers
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import Parameter, Slot, build_initial_snapshot
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.lab.repositories.lab_repo import LabRepository
from apps.potential.providers.doctor_dispatch import DoctorDispatchProvider
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.core.config import Settings
from libs.doctor_link import CandidateDoctorSink, CaseHistoryReader
from libs.files.capture import FileCaptureService
from libs.lab_link import LabDispatcher
from libs.llm.engine.document_reader import DocumentReaderService
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.delivered_refs import DeliveredRefsProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.link_tokens import LinkTokenProvider
from libs.providers.observer_proposals import ObserverProposalsProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.rooms import RoomsProvider
from libs.providers.topic_turns import TopicTurnsProvider
from libs.repositories.protocols import ContactByIdReader, ManagerAuthChecker
from libs.storage.blob import BlobStore
from libs.vision.prefetch import VisionPrefetchService

pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]

_GROUP = -1009999
_ids = itertools.count(1000)


def _bot() -> AsyncMock:
    bot = AsyncMock(spec=Bot)
    bot.create_forum_topic.return_value = SimpleNamespace(
        message_thread_id=777, name="t", icon_color=1
    )
    bot.send_photo.side_effect = lambda **k: SimpleNamespace(message_id=next(_ids))
    bot.send_document.side_effect = lambda **k: SimpleNamespace(message_id=next(_ids))
    bot.send_video.side_effect = lambda **k: SimpleNamespace(message_id=next(_ids))
    bot.send_message.side_effect = lambda **k: SimpleNamespace(message_id=next(_ids))
    bot.send_media_group.side_effect = lambda **k: [
        SimpleNamespace(message_id=next(_ids)) for _ in k["media"]
    ]
    bot.pin_chat_message.return_value = None
    return bot


class _E2EInfra(Provider):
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

    def __init__(self, pool: asyncpg.Pool, settings: Settings) -> None:
        super().__init__()
        self._pool = pool
        self._settings = settings
        self._bot = _bot()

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
        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        return AsyncMock(spec=FileCaptureService)

    @provide(scope=Scope.APP)
    def blob(self) -> BlobStore:
        return AsyncMock(spec=BlobStore)

    @provide(scope=Scope.APP)
    def checker(self) -> ManagerAuthChecker:
        checker = AsyncMock(spec=ManagerAuthChecker)
        checker.get_by_telegram_id.return_value = None
        return checker

    @provide(scope=Scope.APP)
    def history(self) -> CaseHistoryReader:
        return AsyncMock(spec=CaseHistoryReader)


def _container(pool: asyncpg.Pool, settings: Settings) -> AsyncContainer:
    return make_async_container(
        LinkTokenProvider(),  # change 17: the sinks post the thread
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _E2EInfra(pool, settings),
        ClaudePoolProvider(),
        DialogCaptureProvider(),
        LabSinkProvider(),
        # T35: LabProvider.room_mirror composes the room feed, and a
        # libs provider is never auto-discovered (DI §6).
        RoomsProvider(),
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook
        DoctorDispatchProvider(),
        *get_lab_providers(),
        ObserverProposalsProvider(),  # f7 dialog-service dep (Pool from infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from infra)
        TopicTurnsProvider(),  # f8c: lab intake glance-fork conductor (get_all)
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )


async def _seed_registry(pool: asyncpg.Pool) -> int:
    gid = await pool.fetchval(
        "INSERT INTO call_bot.doctor_groups (tg_group_id, label) VALUES ($1, "
        "'doctor_1') RETURNING id",
        _GROUP,
    )
    did: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Dr Ivanov', 'gynecologist', 90001) RETURNING id"
    )
    await pool.execute(
        "INSERT INTO call_bot.doctor_duties (doctor_id, duty, group_id) "
        "VALUES ($1, 'surrogate_verdict', $2)",
        did,
        gid,
    )
    return did


async def _seed_collected(pool: asyncpg.Pool) -> tuple[int, int]:
    contact_id = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, program_type) "
        "VALUES ('Rahmonova', 'surrogate') RETURNING id"
    )
    repo = LabRepository(pool)
    send_id = await repo.create_send(
        lab_id=7,
        program="surrogate",
        passport_file_id="passport-x",
        contact_id=contact_id,
    )
    base = build_initial_snapshot(LabProgram.SURROGATE, passport_name="RAHMONOVA")
    by_item = {
        "blood_group_rh": Slot(
            panel_item="blood_group_rh",
            filled=True,
            file_id="bfile",
            parameters=[
                Parameter(
                    name="Группа", value="II+", unit="", reference="", flag="normal"
                )
            ],
        )
    }
    slots = [by_item.get(s.panel_item, s) for s in base.slots]
    await repo.set_snapshot(send_id, base.model_copy(update={"slots": slots}))
    await pool.execute(
        "INSERT INTO call_bot.files (category, telegram_file_id, content_hash, "
        "mime, size_bytes, source) VALUES ('analysis_form', 'bfile', 'h', "
        "'application/pdf', 100, 'lab')"
    )
    return contact_id, send_id


async def _sent_count(pool: asyncpg.Pool, contact_id: int) -> int:
    count: int = await pool.fetchval(
        "SELECT count(*) FROM call_bot.candidate_events "
        "WHERE contact_id=$1 AND event_type='sent_to_doctor'",
        contact_id,
    )
    return count


async def _clean(pool: asyncpg.Pool) -> None:
    # ONLY the doctor-side tables — wiping the shared contacts/candidate_events
    # would clobber other session-scoped E2E scenarios on the same worker DB. A
    # leftover doctor REGISTRY is the real pollution source (it makes another
    # test's analyses_collected dispatch to a stale group), so it is what we clear.
    for table in (
        "doctor_case_events",
        "doctor_cases",
        "doctor_nurse",
        "doctor_duties",
        "nurses",
        "doctor_partners",
        "doctor_groups",
    ):
        await pool.execute(f"DELETE FROM call_bot.{table}")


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


@pytest_asyncio.fixture(loop_scope="session")
async def clean_db(test_pool: asyncpg.Pool) -> AsyncIterator[None]:
    await _clean(test_pool)
    yield
    await _clean(test_pool)


async def test_happy_path_dispatch_then_idempotent_replay(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    container = _container(test_pool, settings)
    try:
        svc = await container.get(DoctorDispatchService)
        ok = await svc.dispatch_one(contact_id=contact_id, send_id=send_id)
        assert ok is True

        # the SENT_TO_DOCTOR commit mark landed with the routed duty
        rows = await test_pool.fetch(
            "SELECT payload FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='sent_to_doctor'",
            contact_id,
        )
        assert len(rows) == 1
        assert rows[0]["payload"]["duty"] == "surrogate_verdict"

        # a doctor case + delivery rounds exist
        case_rows = await test_pool.fetch(
            "SELECT snapshot FROM call_bot.doctor_cases WHERE contact_id=$1",
            contact_id,
        )
        assert len(case_rows) == 1
        assert case_rows[0]["snapshot"]["rounds"]  # a round was recorded

        # replay is idempotent — no duplicate event, no new case
        assert await svc.dispatch_one(contact_id=contact_id, send_id=send_id) is True
        assert await _sent_count(test_pool, contact_id) == 1
    finally:
        await container.close()


async def test_failure_then_recovery_via_sweep(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    # No registry seeded → the dispatch cannot route → no event, loud, girl kept.
    contact_id, send_id = await _seed_collected(test_pool)
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, "
        "created_by, created_at) VALUES ($1, 'analyses_collected', $2, 0, "
        "now() - interval '2 hours')",
        contact_id,
        {"send_id": send_id},
    )
    container = _container(test_pool, settings)
    try:
        svc = await container.get(DoctorDispatchService)
        assert await svc.dispatch_one(contact_id=contact_id, send_id=send_id) is False
        assert await _sent_count(test_pool, contact_id) == 0

        # the sweep escalates OUR stuck girl but never loses her (assertions are
        # contact-scoped — other tests' pending rows on the shared DB don't matter)
        with capture_logs() as logs:
            await svc.run_sweep_once()
        stuck = [
            e
            for e in logs
            if e["event"] == "doctor_dispatch_stuck" and e["contact_id"] == contact_id
        ]
        assert stuck
        assert await _sent_count(test_pool, contact_id) == 0  # still pending

        # the owner seeds the registry → the next sweep dispatches her
        await _seed_registry(test_pool)
        # the boot snapshot is APP-scoped; rebuild the container to reload it
        await container.close()
        container = _container(test_pool, settings)
        svc = await container.get(DoctorDispatchService)
        await svc.run_sweep_once()
        assert await _sent_count(test_pool, contact_id) == 1  # never lost
    finally:
        await container.close()
