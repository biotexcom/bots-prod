"""Lab topic sweep job — deletes idle topics + writes back (real PG + fakeredis)."""

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.lab.repositories.lab_repo import LabRepository
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from db.migrate import run_migrations
from libs.core.config import Settings
from libs.core.timezone import now_tashkent
from libs.files.capture import FileCaptureService
from libs.flows.observer_proposals import (
    ClarifyPayload,
    ObserverProposalKind,
    ObserverProposalsRepo,
    ProposalConfidence,
    ProposalFate,
)
from libs.llm.engine.document_reader import DocumentReaderService
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.delivered_refs import DeliveredRefsProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.link_tokens import LinkTokenProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.observer_proposals import ObserverProposalsProvider
from libs.providers.rooms import RoomsProvider
from libs.providers.topic_turns import TopicTurnsProvider
from libs.vision.prefetch import VisionPrefetchService
from scheduled_jobs import _run_lab_topic_sweep_once
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

LAB_ID = 7
GROUP_ID = -1001234567890


class _Infra(Provider):
    @provide(scope=Scope.APP)
    def storage(self) -> BaseStorage:
        return MemoryStorage()

    def __init__(self, settings: Settings, pool: asyncpg.Pool, bot: Bot) -> None:
        super().__init__()
        self._settings = settings
        self._pool = pool
        self._bot = bot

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
        return self._bot

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        return self._pool

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        return AsyncMock(spec=FileCaptureService)


async def test_sweep_deletes_idle_writes_back_skips_fresh_and_noshow(
    settings: Settings, test_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(test_pool)

    # idle 25h, arrived, with a live topic + a board card → swept + repainted
    idle = await repo.create_send(lab_id=LAB_ID, program="donor", passport_file_id="p1")
    await repo.set_snapshot(idle, build_initial_snapshot(LabProgram.DONOR, None))
    await repo.mark_came(idle, created_by=1)
    await repo.set_topic_thread(idle, 55, restored=False, created_by=1)
    await repo.set_board_message_id(idle, 42)

    # fresh (idle 1h) with a topic → untouched
    fresh = await repo.create_send(
        lab_id=LAB_ID, program="donor", passport_file_id="p2"
    )
    await repo.mark_came(fresh, created_by=1)
    await repo.set_topic_thread(fresh, 56, restored=False, created_by=1)

    # no-show with a topic → a CANDIDATE since lab-one §4.1 (the status
    # exclusion is gone), but closed moments ago, so not deletable yet
    noshow = await repo.create_send(
        lab_id=LAB_ID, program="donor", passport_file_id="p3"
    )
    await repo.set_topic_thread(noshow, 57, restored=False, created_by=1)
    await repo.mark_no_show(noshow, created_by=1)

    await test_pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$2 WHERE id=$1",
        idle,
        now_tashkent() - timedelta(hours=25),
    )
    await test_pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$2 WHERE id=ANY($1::bigint[])",
        [fresh, noshow],
        now_tashkent() - timedelta(hours=1),
    )

    # 1c §4.9: DB-backed registry — seed the lab_partners row.
    await test_pool.execute(
        "DELETE FROM call_bot.lab_partner_operators WHERE lab_id = $1", LAB_ID
    )
    await test_pool.execute("DELETE FROM call_bot.lab_partners WHERE id = $1", LAB_ID)
    await test_pool.execute(
        """
        INSERT INTO call_bot.lab_partners
            (id, name, language, group_id)
        OVERRIDING SYSTEM VALUE
        VALUES ($1, 'Lab', 'uz', $2)
        """,
        LAB_ID,
        GROUP_ID,
    )
    # T24: the registry needs the lab's ROOM row, not just its partner row.
    await test_pool.execute(
        "DELETE FROM call_bot.rooms WHERE owner_kind = 'lab' AND owner_id = $1",
        LAB_ID,
    )
    await test_pool.execute(
        """
        INSERT INTO call_bot.rooms (owner_kind, owner_id, language, group_id)
        VALUES ('lab', $1, 'uz', $2)
        """,
        LAB_ID,
        GROUP_ID,
    )
    # f7: a pending observer proposal on the idle topic must expire with it.
    proposals = ObserverProposalsRepo(test_pool, brain_version="test")
    pending_pid = await proposals.insert_raise(
        contact_id=None,
        surface="lab",
        chat_id=GROUP_ID,
        thread_id=55,
        kind=ObserverProposalKind.CLARIFY,
        confidence=ProposalConfidence.UNSURE,
        summary="pending on the idle topic",
        payload=ClarifyPayload(body="pending on the idle topic"),
        trigger_span=None,
        model="sonnet-5",
    )

    bot = AsyncMock(spec=Bot)
    container = make_async_container(
        LinkTokenProvider(),  # change 17: the sinks post the thread
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _Infra(settings, test_pool, bot),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _Infra)
        ObserverProposalsProvider(),  # f7 sweep expiry dep (Pool from _Infra)
        DeliveredRefsProvider(),
        TopicTurnsProvider(),  # f8b deliveries map (Pool from _Infra)
        LabSinkProvider(),
        # T35: LabProvider.room_mirror composes the room feed, and a
        # libs provider is never auto-discovered (DI §6).
        RoomsProvider(),
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook  # C-Exec-4
        *get_lab_providers(),
    )
    app = MagicMock()
    app.state.dishka_container = container
    try:
        await _run_lab_topic_sweep_once(app)
    finally:
        await container.close()

    # the idle topic was deleted on Telegram + its DB thread NULLed
    bot.delete_forum_topic.assert_awaited_once_with(
        chat_id=GROUP_ID, message_thread_id=55
    )
    swept = await repo.get(idle)
    assert swept is not None and swept.topic_thread_id is None
    # fix-2 §4.10: the swept send's board card keyboard was repainted (🟢 → 🔵).
    assert any(
        c.kwargs.get("message_id") == 42
        for c in bot.edit_message_reply_markup.await_args_list
    )
    # fresh untouched; no-show never had its (excluded) topic touched
    fresh_send = await repo.get(fresh)
    assert fresh_send is not None and fresh_send.topic_thread_id == 56
    # f7: the swept topic's pending proposal was marked expired
    expired_row = await proposals.get(pending_pid)
    assert expired_row is not None and expired_row.fate is ProposalFate.EXPIRED


async def test_a_closed_rounds_deletion_kills_the_whole_channel(
    settings: Settings,
    test_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    """lab-one §4.3: when a CLOSED round's topic goes, the board buttons, the
    operator's Claude surface and the manager's reply affordance go with it —
    and no 🔵 recreate is ever painted (§4.4: a new dispatch, not a rebuild)."""
    await run_migrations(test_pool)
    repo = LabRepository(test_pool)
    contact = await create_test_contact_pg(test_pool, name="Closed Girl")
    await test_pool.execute(
        "UPDATE call_bot.contacts SET assigned_to = $2 WHERE id = $1", contact.id, 777
    )
    sid = await repo.create_send(
        lab_id=LAB_ID,
        program="donor",
        passport_file_id="p1",
        contact_id=contact.id,
    )
    await repo.set_topic_thread(sid, 55, restored=False, created_by=1)
    await repo.set_board_message_id(sid, 42)
    await repo.mark_cancelled(sid, reason="closed_by_manager", created_by=1)
    # closed 6h ago and quiet since — the 5h arm fires, the exchange is empty
    await test_pool.execute(
        "UPDATE call_bot.lab_events SET created_at=$2 "
        "WHERE send_id=$1 AND event_type='cancelled'",
        sid,
        now_tashkent() - timedelta(hours=6),
    )
    await test_pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$2 WHERE id=$1",
        sid,
        now_tashkent() - timedelta(hours=6),
    )
    await test_pool.execute(
        "DELETE FROM call_bot.lab_partner_operators WHERE lab_id = $1", LAB_ID
    )
    await test_pool.execute("DELETE FROM call_bot.lab_partners WHERE id = $1", LAB_ID)
    await test_pool.execute(
        """
        INSERT INTO call_bot.lab_partners (id, name, language, group_id)
        OVERRIDING SYSTEM VALUE VALUES ($1, 'Lab', 'uz', $2)
        """,
        LAB_ID,
        GROUP_ID,
    )
    # T24: the registry needs the lab's ROOM row, not just its partner row.
    await test_pool.execute(
        "DELETE FROM call_bot.rooms WHERE owner_kind = 'lab' AND owner_id = $1",
        LAB_ID,
    )
    await test_pool.execute(
        """
        INSERT INTO call_bot.rooms (owner_kind, owner_id, language, group_id)
        VALUES ('lab', $1, 'uz', $2)
        """,
        LAB_ID,
        GROUP_ID,
    )

    bot = AsyncMock(spec=Bot)
    container = make_async_container(
        RoomsProvider(),  # T35: room_mirror composes the feed + the translator
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        LinkTokenProvider(),
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _Infra(settings, test_pool, bot),
        ClaudePoolProvider(),
        DialogCaptureProvider(),
        ObserverProposalsProvider(),
        DeliveredRefsProvider(),
        TopicTurnsProvider(),
        LabSinkProvider(),
        MirrorProvider(),
        *get_lab_providers(),
    )
    app = MagicMock()
    app.state.dishka_container = container
    try:
        await _run_lab_topic_sweep_once(app)
    finally:
        await container.close()

    bot.delete_forum_topic.assert_awaited_once_with(
        chat_id=GROUP_ID, message_thread_id=55
    )
    swept = await repo.get(sid)
    assert swept is not None and swept.topic_thread_id is None
    # the board card lost its keyboard entirely — no 🔵 recreate for a closed round
    card_edits = [
        c
        for c in bot.edit_message_reply_markup.await_args_list
        if c.args[:2] == (GROUP_ID, 42) or c.kwargs.get("message_id") == 42
    ]
    assert card_edits, "the closed round's board card was never repainted"
    assert all(
        (c.args[2] if len(c.args) > 2 else c.kwargs.get("reply_markup")) is None
        for c in card_edits
    )
