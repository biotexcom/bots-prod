"""ф5а T15 — the verdict flow end to end, over the REAL conductor.

Drives the REAL chain over real Postgres: dispatch (ф4) → the doctor taps a kind
→ people WRITE into the topic (enqueue-only handlers) → the conductor debounces
the burst into ONE batched brain turn → ✅ (rights-gated, off-handler) runs the
REAL `record_response` tool → the real sink writes the candidate event → the
real board service posts the verdict fresh into the topic — never pinned since
fix-4 (F2-59 §1) — → the manager's fold closes the blue line.

Only two boundaries are faked: the Telegram Bot (`AsyncMock(spec=Bot)`) and the
model turn (`run_once` — testing.md §25: a real `claude` subprocess is never
spawned). The CONFIRMED turn's stub calls the real registered tool with the
handler-built `ToolContext`, so the tool, its invariants and the sink all run.
"""

from __future__ import annotations

import asyncio
import itertools
from collections.abc import AsyncIterator, Callable
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import asyncpg
import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.doctor.features.dialog.handlers import create_doctor_dialog_router
from apps.doctor.features.dialog.runner import build_doctor_batch_runner
from apps.doctor.providers import get_all_providers as get_doctor_providers
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import Parameter, Slot, build_initial_snapshot
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.lab.repositories.lab_repo import LabRepository
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.providers.doctor_dispatch import DoctorDispatchProvider
from apps.potential.providers.doctor_sink import DoctorSinkProvider
from apps.potential.providers.lab_sink import LabSinkProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.potential_session import PotentialSessionProvider
from apps.potential.providers.thread_notify import ThreadNotifyProvider
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from libs.core.config import Settings
from libs.doctor_link import CaseBrainFacts, CaseHistoryReader
from libs.files.capture import FileCaptureService
from libs.flows import topic_turns
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.llm.engine.document_reader import DocumentReaderService
from libs.models.enums import Surface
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
from libs.templates.observer import ObserverTemplates
from libs.vision.prefetch import VisionPrefetchService
from tests.mock_server.helpers import topic_storage_key

pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]

_GROUP = -1008888
_THREAD = 777
_DOCTOR_TG = 90501
_NURSE_TG = 90502
_BOT_ID = 1
_KEY = TopicKey(chat_id=_GROUP, thread_id=_THREAD)
_ids = itertools.count(5000)


def _bot() -> AsyncMock:
    bot = AsyncMock(spec=Bot)
    bot.id = _BOT_ID
    bot.me.return_value = SimpleNamespace(username="doc_helper_bot", first_name="Bot")
    bot.create_forum_topic.return_value = SimpleNamespace(
        message_thread_id=_THREAD, name="t", icon_color=1
    )
    for method in ("send_photo", "send_document", "send_video", "send_message"):
        getattr(bot, method).side_effect = lambda *a, **k: SimpleNamespace(
            message_id=next(_ids)
        )
    bot.send_media_group.side_effect = lambda *a, **k: [
        SimpleNamespace(message_id=next(_ids)) for _ in k["media"]
    ]
    bot.pin_chat_message.return_value = None
    return bot


class _E2EInfra(Provider):
    def __init__(self, pool: asyncpg.Pool, settings: Settings, bot: AsyncMock) -> None:
        super().__init__()
        self._pool = pool
        self._settings = settings
        self._bot = bot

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
    def storage(self) -> BaseStorage:
        # ф5а: the batch runner reads the topic-shared FSM through BaseStorage;
        # the tests' hand-built FSMContext uses the SAME instance + the
        # CHAT_TOPIC key, so both read one truth.
        return MemoryStorage()

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        return AsyncMock(spec=FileCaptureService)

    @provide(scope=Scope.APP)
    def blob(self) -> BlobStore:
        return AsyncMock(spec=BlobStore)

    @provide(scope=Scope.APP)
    def history(self) -> CaseHistoryReader:
        # The potential-side facts port (its own adapter is unit-tested) — the
        # doctor conduit only needs the text it returns.
        reader = AsyncMock(spec=CaseHistoryReader)
        reader.case_brain_facts.return_value = CaseBrainFacts(
            history="HISTORY:\n2026-07-10 — analyses collected",
            donor_age_gate_open=True,
            age_line_ru="донор по возрасту: открыт (24)",
        )
        return reader

    @provide(scope=Scope.APP)
    def checker(self) -> ManagerAuthChecker:
        checker = AsyncMock(spec=ManagerAuthChecker)
        checker.get_by_telegram_id.return_value = None
        return checker


def _container(
    pool: asyncpg.Pool, settings: Settings, bot: AsyncMock
) -> AsyncContainer:
    return make_async_container(
        LinkTokenProvider(),  # change 17: the sinks post the thread
        ThreadNotifyProvider(),
        PotentialSessionProvider(),
        _E2EInfra(pool, settings, bot),
        ClaudePoolProvider(),
        DialogCaptureProvider(),
        TopicTurnsProvider(),  # ф5а: the real conductor under test
        LabSinkProvider(),
        # T35: LabProvider.room_mirror composes the room feed, and a
        # libs provider is never auto-discovered (DI §6).
        RoomsProvider(),
        LlmUsageProvider(),  # the translator's cost row (DI §6: by hand)
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook
        DoctorSinkProvider(),
        MirrorProvider(),  # fix-3 §4.8: the sinks' instant-repaint hook
        DoctorDispatchProvider(),
        *get_lab_providers(),
        ObserverProposalsProvider(),  # f7 dialog-service dep (Pool from infra)
        DeliveredRefsProvider(),  # f8b deliveries map (Pool from infra)
        _RelaySeamsStub(),
        *get_doctor_providers(),
    )


async def _wire_conductor(container: AsyncContainer) -> TopicTurnConductor:
    """What the feature `setup()` does in production: register the REAL doctor
    batch runner on the container's conductor."""
    conductor = await container.get(TopicTurnConductor)
    conductor.register_runner(
        Surface.DOCTOR_OPERATOR, build_doctor_batch_runner(container)
    )
    return conductor


async def _seed_registry(pool: asyncpg.Pool) -> int:
    gid = await pool.fetchval(
        "INSERT INTO call_bot.doctor_groups (tg_group_id, label) VALUES ($1, "
        "'doctor_1') RETURNING id",
        _GROUP,
    )
    did: int = await pool.fetchval(
        "INSERT INTO call_bot.doctor_partners (full_name, medical_role, telegram_id) "
        "VALUES ('Иванова Наталья', 'gynecologist', $1) RETURNING id",
        _DOCTOR_TG,
    )
    await pool.execute(
        "INSERT INTO call_bot.doctor_duties (doctor_id, duty, group_id) "
        "VALUES ($1, 'surrogate_verdict', $2)",
        did,
        gid,
    )
    nid = await pool.fetchval(
        "INSERT INTO call_bot.nurses (full_name, telegram_id) "
        "VALUES ('Сидорова Анна', $1) RETURNING id",
        _NURSE_TG,
    )
    await pool.execute(
        "INSERT INTO call_bot.doctor_nurse (doctor_id, nurse_id) VALUES ($1, $2)",
        did,
        nid,
    )
    return did


async def _seed_collected(pool: asyncpg.Pool) -> tuple[int, int]:
    contact_id = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, program_type) "
        "VALUES ('Каримова Камила', 'surrogate') RETURNING id"
    )
    repo = LabRepository(pool)
    send_id = await repo.create_send(
        lab_id=7,
        program="surrogate",
        passport_file_id="passport-x",
        contact_id=contact_id,
    )
    base = build_initial_snapshot(LabProgram.SURROGATE, passport_name="КАРИМОВА")
    filled = Slot(
        panel_item="blood_group_rh",
        filled=True,
        file_id="bfile",
        parameters=[
            Parameter(
                name="Гемоглобин",
                value="90",
                unit="г/л",
                reference="120-150",
                flag="below",
            )
        ],
    )
    slots = [filled if s.panel_item == "blood_group_rh" else s for s in base.slots]
    await repo.set_snapshot(send_id, base.model_copy(update={"slots": slots}))
    await pool.execute(
        "INSERT INTO call_bot.files (category, telegram_file_id, content_hash, "
        "mime, size_bytes, source) VALUES ('analysis_form', 'bfile', 'h5', "
        "'application/pdf', 100, 'lab')"
    )
    return contact_id, send_id


async def _clean(pool: asyncpg.Pool) -> None:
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
    """f7: DoctorDialogProvider.relay_executor adds graph edges this container
    does not exercise — the REAL sink + lab dispatcher are already provided;
    only the contact reader is stubbed for dishka's whole-graph validation."""

    @provide(scope=Scope.APP)
    def contact_reader(self) -> ContactByIdReader:
        return AsyncMock(spec=ContactByIdReader)


@pytest_asyncio.fixture(loop_scope="session")
async def clean_db(test_pool: asyncpg.Pool) -> AsyncIterator[None]:
    await _clean(test_pool)
    yield
    await _clean(test_pool)


@pytest.fixture(autouse=True)
def fast_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.01)
    monkeypatch.setattr(topic_turns, "MAX_BATCH_WAIT_S", 0.05)


async def _topic_state(container: AsyncContainer) -> FSMContext:
    """The topic-shared FSM (CHAT_TOPIC key) over the container's storage —
    exactly the context the runner and the confirm handler read."""
    storage = await container.get(BaseStorage)
    return FSMContext(storage=storage, key=topic_storage_key(_GROUP, _THREAD, _BOT_ID))


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


def _msg(text: str, bot: AsyncMock, user_id: int = _DOCTOR_TG) -> MagicMock:
    msg = MagicMock()
    msg.text = text
    msg.chat.id = _GROUP
    msg.message_id = next(_ids)
    msg.message_thread_id = _THREAD
    msg.from_user.id = user_id
    msg.bot = bot
    msg.reply_to_message = None
    return msg


def _cb(data: str, bot: AsyncMock, user_id: int = _DOCTOR_TG) -> MagicMock:
    cb = MagicMock()
    cb.data = data
    cb.from_user.id = user_id
    cb.from_user.is_bot = False
    cb.message.chat.id = _GROUP
    cb.message.message_id = next(_ids)
    cb.message.message_thread_id = _THREAD
    cb.bot = bot
    cb.answer = AsyncMock()
    return cb


async def _case_id(pool: asyncpg.Pool, contact_id: int) -> int:
    cid: int = await pool.fetchval(
        "SELECT id FROM call_bot.doctor_cases WHERE contact_id=$1", contact_id
    )
    return cid


async def _write(
    container: AsyncContainer,
    bot: AsyncMock,
    text: str,
    *,
    user_id: int = _DOCTOR_TG,
) -> int:
    """One human line lands in the topic — ENQUEUE-only (ф5а §4.18-A6).
    Returns the line's message_id (the #id the brain may cite)."""
    handler = _handler(create_doctor_dialog_router().message, "on_doctor_dialog_text")
    msg = _msg(text, bot, user_id)
    async with container() as request:
        await handler(
            msg, state=await _topic_state(container), dishka_container=request
        )
    return int(msg.message_id)


async def _wait(cond: Callable[[], bool], timeout: float = 5.0) -> None:
    async def _poll() -> None:
        while not cond():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(_poll(), timeout=timeout)


async def _press_confirm(
    container: AsyncContainer,
    bot: AsyncMock,
    *,
    tool_args: dict[str, Any] | None,
    user_id: int = _DOCTOR_TG,
) -> MagicMock:
    """✅ — rights-gated in the handler (D5); the CONFIRMED turn runs OFF-handler
    and calls the REAL record_response with the handler-built ToolContext
    (real tool → real invariants → real sink). `tool_args=None` = the press is
    expected to be refused before any model turn."""
    from libs.llm.mcp.registry import all_tools

    ran = asyncio.Event()

    async def confirmed_turn(*args: Any, **kwargs: Any) -> tuple[str, str | None]:
        tool = next(t for t in all_tools() if t.name == "record_response")
        assert tool_args is not None, "confirm turn ran for a press that must refuse"
        await tool.run(tool_args, kwargs["tool_context"])
        ran.set()
        return ("Записал.", None)

    handler = _handler(
        create_doctor_dialog_router().callback_query, "on_doctor_confirm"
    )
    cb = _cb("flow:confirm", bot, user_id)
    # f8a: the press gate resolves by the PRESSED message id — press the REAL
    # proposal message (its keyboard carrier), not a fresh id.
    from libs.flows.observer_proposals import ObserverProposalsRepo

    async with container() as probe:
        pending = await (await probe.get(ObserverProposalsRepo)).latest_pending(
            _GROUP, _THREAD
        )
    if pending is not None and pending.proposal_msg_id is not None:
        cb.message.message_id = pending.proposal_msg_id
    async with container() as request:
        with patch(
            "libs.flows.brain_dialog.run_once", AsyncMock(side_effect=confirmed_turn)
        ):
            await handler(
                cb,
                state=await _topic_state(container),
                callback_answer=MagicMock(),
                dishka_container=request,
            )
            if tool_args is not None:
                await asyncio.wait_for(ran.wait(), timeout=5)
    return cb


async def _verdict_events(pool: asyncpg.Pool, contact_id: int) -> list[CandidateEvent]:
    evs = await CandidateEventsRepository(pool).get_for_contact(contact_id)
    return [e for e in evs if e.event_type == EventType.DOCTOR_VERDICT]


def _plan(closing: bool = True) -> list[dict[str, Any]]:
    steps = [
        {
            "order": 1,
            "step": "treatment",
            "text_ru": "Феррум Лек 1 таб × 2 р/день, 1 месяц",
            "text_uz": "Ferrum Lek 1 tab × 2 marta kuniga, 1 oy",
            "drug": "Феррум Лек",
            "dose": "1 таб × 2 р/день",
            "duration": "1 месяц",
            "closing": False,
        }
    ]
    if closing:
        steps.append(
            {
                "order": 2,
                "step": "analyses",
                "text_ru": "ОАК повторно после курса",
                "text_uz": "Kursdan keyin UQT qayta",
                "closing": True,
            }
        )
    return steps


async def _dispatch_girl(
    container: AsyncContainer,
    test_pool: asyncpg.Pool,
    *,
    contact_id: int,
    send_id: int,
) -> tuple[int, Any]:
    """Dispatch the girl to her doctor (f7: no kind taps exist — the kind is
    classified from words). Returns (case_id, snapshot)."""
    svc = await container.get(DoctorDispatchService)
    assert await svc.dispatch_one(contact_id=contact_id, send_id=send_id) is True
    case_id = await _case_id(test_pool, contact_id)
    snap = await test_pool.fetchval(
        "SELECT snapshot FROM call_bot.doctor_cases WHERE id=$1", case_id
    )
    return case_id, snap


async def test_two_writers_one_dialog_citation_double_lock_and_fold_close(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    """The design's scenario 1: a doctor + nurse burst becomes ONE batched turn
    whose prompt carries BOTH #id-tagged lines; the nurse's ✅ is refused at the
    press (D5 finger-half); the doctor's ✅ commits through the REAL tool with
    the cited author verified in CODE (B1 words-half); the manager's fold closes."""
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    bot = _bot()
    container = _container(test_pool, settings, bot)
    try:
        conductor = await _wire_conductor(container)
        case_id, snap = await _dispatch_girl(
            container, test_pool, contact_id=contact_id, send_id=send_id
        )
        assert case_id

        # 2. TWO writers land within the quiet window → ONE batched brain turn
        prompts: list[str] = []

        async def scripted(*args: Any, **kwargs: Any) -> tuple[str, str | None]:
            prompts.append(args[3])
            return (
                "Вердикт: сначала лечение.\n[[TOAST: Записываю вердикт…]]\n[[CONFIRM]]",
                None,
            )

        with patch("libs.flows.brain_dialog.run_once", AsyncMock(side_effect=scripted)):
            doctor_mid = await _write(
                container, bot, "феррум лек 1 таб 2 раза в день месяц, потом оак"
            )
            nurse_mid = await _write(container, bot, "карта чистая", user_id=_NURSE_TG)
            await _wait(lambda: len(prompts) == 1)
            await _wait(lambda: not conductor._rt(_KEY).lock.locked())

        prompt = prompts[0]
        assert f"#{doctor_mid}] Иванова Наталья (doctor):" in prompt
        assert f"#{nurse_mid}] Сидорова Анна (nurse):" in prompt
        assert prompt.count("INPUT:") == 1  # one batch, one picture

        state = await _topic_state(container)
        assert await state.get_state() == BrainDialogSG.in_dialog.state
        data = await state.get_data()
        assert data["confirm_body"] == "Вердикт: сначала лечение."

        # 3. the NURSE presses ✅ → refused (f8a §4.1: she is a clinic member but
        # not the designated presser, so the NAMED «who may press» toast).
        nurse_cb = await _press_confirm(
            container, bot, tool_args=None, user_id=_NURSE_TG
        )
        nurse_cb.answer.assert_awaited_once_with(
            text=ObserverTemplates.press_owner_toast("Иванова Наталья")
        )
        assert await _verdict_events(test_pool, contact_id) == []

        # 4. the DOCTOR presses ✅ — the real tool verifies the CITED author
        file_no = snap["rounds"][-1]["file_refs"][0]["file_no"]
        pins_before_verdict = bot.pin_chat_message.await_count  # card pin only
        await _press_confirm(
            container,
            bot,
            tool_args={
                "kind": "cure_first",
                "motivation": "ОАК — гемоглобин 90, анемия",
                "reason_code": "hemoglobin",
                "evidence_file_nos": [file_no],
                "plan": _plan(),
                "authorized_by_message_id": doctor_mid,
            },
        )
        evs = await _wait_verdict_committed(test_pool, contact_id)
        p = evs[0].payload
        assert p["kind"] == "cure_first"
        assert p["duty"] == "surrogate_verdict"
        assert p["evidence_file_ids"]  # numbers resolved to ids by the CODE
        assert p["clinician_kind"] == "doctor"  # the CITED author's right
        assert evs[0].created_by == _DOCTOR_TG  # the presser (event-row column)
        # fix-4 F2-59 §1: committing the verdict adds NO pin — the card pin
        # from dispatch is the only one this journey ever makes.
        assert bot.pin_chat_message.await_count == pins_before_verdict

        # the dialog is over on the SHARED topic state
        await _wait_state_none(container)

        # 5. the manager's card closes the blue line by itself
        events = await CandidateEventsRepository(test_pool).get_for_contact(contact_id)
        fold = compute_doctor_1st(events, now=evs[0].created_at.date())
        assert fold.kind is TrackBStageKind.CLOSED_SUCCESS
        assert fold.awaiting_conclusion is False
        assert fold.verdict == "cure_first"
        await conductor.shutdown()
    finally:
        await container.close()


async def _wait_verdict_committed(
    pool: asyncpg.Pool, contact_id: int
) -> list[CandidateEvent]:
    """Poll the off-handler confirm home: exactly ONE verdict event committed."""
    for _ in range(200):
        evs = await _verdict_events(pool, contact_id)
        if evs:
            break
        await asyncio.sleep(0.01)
    evs = await _verdict_events(pool, contact_id)
    assert len(evs) == 1
    return evs


async def _wait_state_none(container: AsyncContainer) -> None:
    state = await _topic_state(container)

    async def _poll() -> None:
        while await state.get_state() is not None:
            await asyncio.sleep(0.01)

    await asyncio.wait_for(_poll(), timeout=5)


async def test_rebuild_before_send_discards_the_stale_draft(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    """The design's scenario 2: line B lands while A's turn is running → the
    first draft is DISCARDED (nothing posted), and the re-run's prompt carries
    A + B."""
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    bot = _bot()
    container = _container(test_pool, settings, bot)
    try:
        conductor = await _wire_conductor(container)
        svc = await container.get(DoctorDispatchService)
        await svc.dispatch_one(contact_id=contact_id, send_id=send_id)

        prompts: list[str] = []
        first_running = asyncio.Event()
        release = asyncio.Event()

        async def slow_then_fast(*args: Any, **kwargs: Any) -> tuple[str, str | None]:
            prompts.append(args[3])
            if len(prompts) == 1:
                first_running.set()
                await release.wait()  # hold turn A open while B lands
            return ("Понял, жду деталей.", None)

        with patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(side_effect=slow_then_fast),
        ):
            await _write(container, bot, "анемия")
            await asyncio.wait_for(first_running.wait(), timeout=5)
            # a new line lands WHILE the first turn is streaming
            await _write(container, bot, "и ещё низкий ферритин")
            release.set()
            await _wait(lambda: len(prompts) == 2)
            await _wait(lambda: not conductor._rt(_KEY).lock.locked())

        # the discarded draft posted NOTHING; the re-run sees the full picture
        assert "анемия" in prompts[1] and "ферритин" in prompts[1]
        assert prompts[1].count("INPUT:") == 1
        sent_texts = [c.kwargs.get("text", "") for c in bot.send_message.call_args_list]
        assert sum("Понял, жду деталей." in t for t in sent_texts) == 1
        await conductor.shutdown()
    finally:
        await container.close()


async def test_restart_recovery_replays_the_buffered_line(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    """The design's scenario 3: a line buffered in Redis survives the process —
    a FRESH conductor's startup flush re-runs it (D2: queue durable, timers not)."""
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    bot = _bot()
    container = _container(test_pool, settings, bot)
    try:
        conductor = await _wire_conductor(container)
        svc = await container.get(DoctorDispatchService)
        await svc.dispatch_one(contact_id=contact_id, send_id=send_id)

        # the line is pushed straight into the queue — no timer exists for it
        # (the "old process" died before its debounce fired).
        await conductor.queue.push(
            _KEY,
            TopicLine(
                message_id=next(_ids),
                from_id=_DOCTOR_TG,
                text="подходит, всё чисто",
                surface=Surface.DOCTOR_OPERATOR.value,
                ts="2026-07-14T10:32:00+05:00",
            ),
        )

        prompts: list[str] = []

        async def scripted(*args: Any, **kwargs: Any) -> tuple[str, str | None]:
            prompts.append(args[3])
            return ("❓ На чём основано решение?", None)

        with patch("libs.flows.brain_dialog.run_once", AsyncMock(side_effect=scripted)):
            await conductor.flush_pending_on_startup()
            await _wait(lambda: len(prompts) == 1)

        assert "подходит, всё чисто" in prompts[0]
        # the commit lands after the runner returns — poll, don't race it
        for _ in range(200):
            if await conductor.queue.size(_KEY) == 0:
                break
            await asyncio.sleep(0.01)
        assert await conductor.queue.size(_KEY) == 0  # committed after the run
        await conductor.shutdown()
    finally:
        await container.close()


async def test_a_tool_refusal_writes_nothing_and_closes_the_dialog(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    bot = _bot()
    container = _container(test_pool, settings, bot)
    try:
        conductor = await _wire_conductor(container)
        svc = await container.get(DoctorDispatchService)
        await svc.dispatch_one(contact_id=contact_id, send_id=send_id)

        prompts: list[str] = []

        async def scripted(*args: Any, **kwargs: Any) -> tuple[str, str | None]:
            prompts.append(args[3])
            return ("Вердикт: лечение.\n[[TOAST: Записываю…]]\n[[CONFIRM]]", None)

        with patch("libs.flows.brain_dialog.run_once", AsyncMock(side_effect=scripted)):
            doctor_mid = await _write(container, bot, "лечение")
            await _wait(lambda: len(prompts) == 1)
            await _wait(lambda: not conductor._rt(_KEY).lock.locked())

        # the brain forgot the evidence on a REJECT — the CODE refuses
        # (policy B: motivation+evidence stay mandatory on rejected).
        await _press_confirm(
            container,
            bot,
            tool_args={
                "kind": "rejected",
                "motivation": "анемия",
                "reason_code": "hemoglobin",
                "evidence_file_nos": [],
                "plan": [],
                "authorized_by_message_id": doctor_mid,
            },
        )
        await asyncio.sleep(0.1)  # let the off-handler coro settle

        assert await _verdict_events(test_pool, contact_id) == []
        # Owner revision 2026-07-18: the screen left at the press — the refusal
        # CLOSES the dialog (state cleared); the error topic pages, the pending
        # row stays for the manual owner operation.
        state = await _topic_state(container)
        assert await state.get_state() is None
        case_id = await _case_id(test_pool, contact_id)
        committed = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.doctor_case_events "
            "WHERE case_id=$1 AND event_type='verdict_committed'",
            case_id,
        )
        assert committed == 0
        await conductor.shutdown()
    finally:
        await container.close()
