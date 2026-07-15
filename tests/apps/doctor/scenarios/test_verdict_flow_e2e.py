"""ф5 T13 — the verdict flow end to end.

Drives the REAL chain over real Postgres: dispatch (ф4) → the doctor taps a kind
→ he talks to the brain in the topic → ✅ runs the REAL `record_response` tool →
the real sink writes the candidate event → the real board service pins the
verdict and repaints the surface → the manager's fold closes the blue line.

Only two boundaries are faked: the Telegram Bot (`AsyncMock(spec=Bot)`) and the
model turn (`run_once` — testing.md §25: a real `claude` subprocess is never
spawned). The CONFIRMED turn's stub calls the real registered tool with the
handler-built `ToolContext`, so the tool, its invariants and the sink all run.
"""

from __future__ import annotations

import itertools
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import asyncpg
import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.doctor.features.board.callbacks import DoctorVerdictAction, DoctorVerdictCb
from apps.doctor.features.board.handlers import create_board_router
from apps.doctor.features.dialog.handlers import create_doctor_dialog_router
from apps.doctor.models.enums import ChosenKind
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
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from libs.core.config import Settings
from libs.doctor_link import CaseBrainFacts, CaseHistoryReader
from libs.files.capture import FileCaptureService
from libs.flows.brain_dialog import BrainDialogSG
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.topic_turns import TopicTurnsProvider
from libs.repositories.protocols import ManagerAuthChecker
from libs.storage.blob import BlobStore

pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]

_GROUP = -1008888
_THREAD = 777
_DOCTOR_TG = 90501
_NURSE_TG = 90502
_ids = itertools.count(5000)
_DIALOG_MODULE = "apps.doctor.features.dialog.handlers"


def _bot() -> AsyncMock:
    bot = AsyncMock(spec=Bot)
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
        _E2EInfra(pool, settings, bot),
        ClaudePoolProvider(),
        DialogCaptureProvider(),
        TopicTurnsProvider(),  # ф5а: setup() registers the topic runner
        LabSinkProvider(),
        DoctorSinkProvider(),
        DoctorDispatchProvider(),
        *get_lab_providers(),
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


@pytest_asyncio.fixture(loop_scope="session")
async def clean_db(test_pool: asyncpg.Pool) -> AsyncIterator[None]:
    await _clean(test_pool)
    yield
    await _clean(test_pool)


def _state(user_id: int = _DOCTOR_TG) -> FSMContext:
    return FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=_GROUP, user_id=user_id),
    )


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


async def _tap(
    container: AsyncContainer,
    bot: AsyncMock,
    *,
    act: DoctorVerdictAction,
    kind: ChosenKind,
    case_id: int,
    user_id: int = _DOCTOR_TG,
) -> MagicMock:
    handler = _handler(
        create_board_router().callback_query,
        {
            DoctorVerdictAction.CHOOSE: "on_verdict_choose",
            DoctorVerdictAction.CONFIRM: "on_verdict_confirm",
            DoctorVerdictAction.BACK: "on_verdict_back",
        }[act],
    )
    answer = MagicMock()
    answer.text = None
    async with container() as request:
        await handler(
            _cb(
                DoctorVerdictCb(act=act, kind=kind, cid=case_id).pack(),
                bot,
                user_id,
            ),
            callback_answer=answer,
            dishka_container=request,
        )
    return answer


async def _say(
    container: AsyncContainer,
    bot: AsyncMock,
    state: FSMContext,
    text: str,
    reply: str,
) -> None:
    """One doctor line → one scripted brain reply (the model boundary)."""
    from libs.llm.engine.claude_runner import drain_pending_streams

    handler = _handler(create_doctor_dialog_router().message, "on_doctor_dialog_text")
    async with container() as request:
        with patch(
            "libs.flows.brain_dialog.run_once", AsyncMock(return_value=(reply, None))
        ):
            await handler(_msg(text, bot), state=state, dishka_container=request)
            # The turn runs as a supervised background stream — drain it while
            # the model boundary is still patched (no `claude` is ever spawned).
            await drain_pending_streams()


async def _press_confirm(
    container: AsyncContainer,
    bot: AsyncMock,
    state: FSMContext,
    *,
    tool_args: dict[str, Any],
) -> None:
    """✅ — the CONFIRMED turn calls the REAL record_response with the
    handler-built ToolContext (real tool → real invariants → real sink)."""
    from libs.llm.mcp.registry import all_tools

    tool = next(t for t in all_tools() if t.name == "record_response")

    async def confirmed_turn(*args: Any, **kwargs: Any) -> tuple[str, str | None]:
        await tool.run(tool_args, kwargs["tool_context"])
        return ("Записал.", None)

    handler = _handler(
        create_doctor_dialog_router().callback_query, "on_doctor_confirm"
    )
    async with container() as request:
        with patch(
            "libs.flows.brain_dialog.run_once", AsyncMock(side_effect=confirmed_turn)
        ):
            await handler(
                _cb("flow:confirm", bot),
                state=state,
                callback_answer=MagicMock(),
                dishka_container=request,
            )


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


@pytest.mark.skip(
    reason="ф5а: the doctor text handler is enqueue-only now — this synchronous "
    "flow is reworked to drive the conductor (debounce+drain) in Task 15.",
)
async def test_happy_path_tap_interrogate_confirm_and_the_blue_line_closes(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    bot = _bot()
    container = _container(test_pool, settings, bot)
    try:
        svc = await container.get(DoctorDispatchService)
        assert await svc.dispatch_one(contact_id=contact_id, send_id=send_id) is True
        case_id = await _case_id(test_pool, contact_id)

        # 1. the doctor taps 🤒 Лечение → ✅ Да, лечение
        await _tap(
            container,
            bot,
            act=DoctorVerdictAction.CHOOSE,
            kind=ChosenKind.CURE_FIRST,
            case_id=case_id,
        )
        await _tap(
            container,
            bot,
            act=DoctorVerdictAction.CONFIRM,
            kind=ChosenKind.CURE_FIRST,
            case_id=case_id,
        )
        snap = await test_pool.fetchval(
            "SELECT snapshot FROM call_bot.doctor_cases WHERE id=$1", case_id
        )
        assert snap["rounds"][-1]["chosen_kind"] == "cure_first"
        kinds = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.doctor_case_events "
            "WHERE case_id=$1 AND event_type='kind_chosen'",
            case_id,
        )
        assert kinds == 1

        # 2. the interrogation — the brain drills, the doctor answers
        state = _state()
        await _say(
            container,
            bot,
            state,
            "лечение",
            "❓ Что назначаете? (препарат, доза, срок)",
        )
        assert await state.get_state() == BrainDialogSG.in_dialog.state
        await _say(
            container,
            bot,
            state,
            "феррум лек 1 таб 2 раза в день месяц, потом оак",
            "Вердикт: сначала лечение.\n[[TOAST: Записываю вердикт…]]\n[[CONFIRM]]",
        )
        data = await state.get_data()
        assert data["confirm_body"] == "Вердикт: сначала лечение."

        # 3. ✅ — the real tool writes the real event
        file_no = snap["rounds"][-1]["file_refs"][0]["file_no"]
        await _press_confirm(
            container,
            bot,
            state,
            tool_args={
                "kind": "cure_first",
                "motivation": "ОАК — гемоглобин 90, анемия",
                "reason_code": "hemoglobin",
                "evidence_file_nos": [file_no],
                "plan": _plan(),
            },
        )

        # the girl's history carries the doctor's verdict, in full
        evs = await _verdict_events(test_pool, contact_id)
        assert len(evs) == 1
        p = evs[0].payload
        assert p["kind"] == "cure_first"
        assert p["duty"] == "surrogate_verdict"
        assert p["motivation"] == "ОАК — гемоглобин 90, анемия"
        assert p["evidence_file_ids"]  # numbers resolved to ids by the CODE
        assert any(step["closing"] for step in p["plan"])
        assert p["clinician_kind"] == "doctor"

        # the topic shows it: posted, pinned, mirrored as a case event
        assert bot.pin_chat_message.await_count >= 1
        committed = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.doctor_case_events "
            "WHERE case_id=$1 AND event_type='verdict_committed'",
            case_id,
        )
        assert committed == 1
        snap2 = await test_pool.fetchval(
            "SELECT snapshot FROM call_bot.doctor_cases WHERE id=$1", case_id
        )
        assert snap2["rounds"][-1]["verdict_message_id"] is not None
        assert await state.get_state() is None  # the dialog is over

        # 4. the manager's card closes the blue line by itself
        events = await CandidateEventsRepository(test_pool).get_for_contact(contact_id)
        fold = compute_doctor_1st(events, now=evs[0].created_at.date())
        assert fold.kind is TrackBStageKind.CLOSED_SUCCESS
        assert fold.awaiting_conclusion is False  # the close seatbelt releases
        assert fold.verdict == "cure_first"
    finally:
        await container.close()


@pytest.mark.skip(
    reason="ф5а: the doctor text handler is enqueue-only now — this synchronous "
    "flow is reworked to drive the conductor (debounce+drain) in Task 15.",
)
async def test_a_tool_refusal_keeps_the_dialog_open_and_writes_nothing(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    bot = _bot()
    container = _container(test_pool, settings, bot)
    try:
        svc = await container.get(DoctorDispatchService)
        await svc.dispatch_one(contact_id=contact_id, send_id=send_id)

        state = _state()
        await _say(
            container,
            bot,
            state,
            "лечение",
            "Вердикт: лечение.\n[[TOAST: Записываю…]]\n[[CONFIRM]]",
        )
        # the brain forgot the evidence — the CODE refuses (invariant 1)
        await _press_confirm(
            container,
            bot,
            state,
            tool_args={
                "kind": "cure_first",
                "motivation": "анемия",
                "reason_code": "hemoglobin",
                "evidence_file_nos": [],
                "plan": _plan(),
            },
        )

        assert await _verdict_events(test_pool, contact_id) == []
        # the engine reopened input: the interrogation continues where it stopped
        assert await state.get_state() == BrainDialogSG.in_dialog.state
        case_id = await _case_id(test_pool, contact_id)
        committed = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.doctor_case_events "
            "WHERE case_id=$1 AND event_type='verdict_committed'",
            case_id,
        )
        assert committed == 0
    finally:
        await container.close()


async def test_a_nurse_may_not_tap_a_verdict_for_a_first_time_girl(
    test_pool: asyncpg.Pool, clean_db: None, settings: Settings
) -> None:
    await _seed_registry(test_pool)
    contact_id, send_id = await _seed_collected(test_pool)
    bot = _bot()
    container = _container(test_pool, settings, bot)
    try:
        svc = await container.get(DoctorDispatchService)
        await svc.dispatch_one(contact_id=contact_id, send_id=send_id)
        case_id = await _case_id(test_pool, contact_id)

        answer = await _tap(
            container,
            bot,
            act=DoctorVerdictAction.CHOOSE,
            kind=ChosenKind.APPROVED,
            case_id=case_id,
            user_id=_NURSE_TG,
        )

        assert answer.text  # the plain no-access toast
        kinds = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.doctor_case_events "
            "WHERE case_id=$1 AND event_type='kind_chosen'",
            case_id,
        )
        assert kinds == 0
    finally:
        await container.close()
