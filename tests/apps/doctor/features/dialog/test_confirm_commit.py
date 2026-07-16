"""ф5а T9: ✅ on the confirm screen — the D5 double lock (only a rights holder's
press reaches the model turn), and the CONFIRMED turn runs OFF-handler under the
topic lock (the webhook never holds the isolation lock across a model turn).

A refusal (the tool said no) must leave the dialog exactly where it was; a press
while lines are in flight is skipped stale (the rebuild re-presents a fresh ✅)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.features.dialog.handlers import create_doctor_dialog_router
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import DoctorBoardService
from apps.doctor.services.dialog_service import DoctorDialogService
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.observer_proposals import ObserverProposalsRepo
from libs.flows.topic_turns import (
    SYNTHETIC_CONFIRM_PRESS,
    TopicKey,
    TopicLine,
    TopicTurnConductor,
    TopicTurnQueue,
)
from libs.llm.mcp.registry import ToolContext
from libs.templates.topic_group import TopicGroupTemplates
from tests.mock_server.helpers import topic_storage_key

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_MODULE = "apps.doctor.features.dialog.handlers"
_GROUP = -100_1
_THREAD = 42
_CASE_ID = 11
_DOCTOR_TG = 500
_NURSE_TG = 600
_KEY = TopicKey(chat_id=_GROUP, thread_id=_THREAD)

_REGISTRY = DoctorRegistry(
    groups=(
        DoctorGroupConfig(
            group_db_id=1, tg_group_id=_GROUP, label=DoctorGroupLabel.DOCTOR_1
        ),
    ),
    duties=(
        DutyRow(
            duty_id=1,
            doctor_id=10,
            doctor_telegram_id=_DOCTOR_TG,
            doctor_full_name="Иванова Наталья",
            duty=DoctorDutyKind.SURROGATE_VERDICT,
            group_db_id=1,
            tg_group_id=_GROUP,
            is_primary=True,
        ),
    ),
)


class _Deps(Provider):
    def __init__(self, *, conductor: TopicTurnConductor, **mocks: Any) -> None:
        super().__init__()
        self._conductor = conductor
        self._m = mocks

    @provide(scope=Scope.APP)
    def dialog(self) -> DoctorDialogService:
        proposals = AsyncMock(spec=ObserverProposalsRepo)
        proposals.pending_for_topic.return_value = []
        proposals.open_relays.return_value = []
        proposals.recent_confirmed_relays.return_value = []
        return DoctorDialogService(
            registry=_REGISTRY,
            case_repo=self._m["case_repo"],
            registry_repo=AsyncMock(),
            checker=AsyncMock(),
            history=AsyncMock(),
            collected=AsyncMock(),
            proposals=proposals,
        )

    @provide(scope=Scope.APP)
    def board(self) -> DoctorBoardService:
        return cast(DoctorBoardService, self._m["board"])

    @provide(scope=Scope.APP)
    def manager(self) -> DoctorOperatorProcessManager:
        return cast(DoctorOperatorProcessManager, self._m["manager"])

    @provide(scope=Scope.APP)
    def conductor(self) -> TopicTurnConductor:
        return self._conductor


def _conductor() -> TopicTurnConductor:
    return TopicTurnConductor(TopicTurnQueue(FakeRedis(decode_responses=True)))


def _mocks() -> dict[str, Any]:
    case_repo = AsyncMock(spec=DoctorCaseRepository)
    case_repo.by_thread.return_value = DoctorCase(
        id=_CASE_ID,
        contact_id=77,
        doctor_id=10,
        topic_thread_id=_THREAD,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
        group_db_id=1,
    )
    return {
        "case_repo": case_repo,
        "board": AsyncMock(spec=DoctorBoardService),
        "manager": AsyncMock(spec=DoctorOperatorProcessManager),
    }


def _cb(from_id: int = _DOCTOR_TG) -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = from_id
    cb.message.chat.id = _GROUP
    cb.message.message_id = 610
    cb.message.message_thread_id = _THREAD
    cb.bot = AsyncMock()
    cb.answer = AsyncMock()
    return cb


async def _state(storage: BaseStorage) -> FSMContext:
    state = FSMContext(storage=storage, key=topic_storage_key(_GROUP, _THREAD, 1))
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "case_id": _CASE_ID,
            "contact_id": 77,
            "flow_run_id": "f-1",
            "dialog_msg_ids": [601, 602],
            "confirm_body": "Вердикт: сначала лечение.",
            "confirm_toast": "Записываю вердикт…",
            "initiator_id": _DOCTOR_TG,
            "speaker_map": {"601": _DOCTOR_TG},
        }
    )
    return state


def _handler(name: str) -> Any:
    router = create_doctor_dialog_router()
    for h in router.callback_query.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


async def _wait(cond: Callable[[], bool], timeout: float = 2.0) -> None:
    async def _poll() -> None:
        while not cond():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(_poll(), timeout=timeout)


def _fake_confirm(seen: list[ToolContext], *, commits: bool) -> Any:
    async def fake_confirm_turn(
        deps: Any,
        *,
        tool_context: ToolContext,
        outcome_ok: Any,
        on_success: Any,
        log_extra: Any,
    ) -> None:
        seen.append(tool_context)
        if commits:
            tool_context.signals.verdict_committed = True
            tool_context.signals.verdict_kind = "cure_first"
            tool_context.signals.verdict_has_treatment = True
            tool_context.signals.verdict_has_analyses = True
        if await outcome_ok():
            await on_success()

    return fake_confirm_turn


async def _drive(
    cb: MagicMock,
    mocks: dict[str, Any],
    conductor: TopicTurnConductor,
    storage: BaseStorage,
    seen: list[ToolContext],
    *,
    commits: bool,
) -> FSMContext:
    state = await _state(storage)
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_confirm")
    async with container() as request:
        with patch(f"{_MODULE}.confirm_turn", _fake_confirm(seen, commits=commits)):
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                dishka_container=request,
            )
            # the confirm runs OFF-handler — let the spawned task settle.
            await asyncio.sleep(0.05)
    return state


async def test_doctor_press_runs_the_confirm_off_handler() -> None:
    mocks = _mocks()
    conductor = _conductor()
    storage = MemoryStorage()
    seen: list[ToolContext] = []
    state = await _drive(_cb(), mocks, conductor, storage, seen, commits=True)
    await _wait(lambda: mocks["board"].commit_verdict_surface.await_count > 0)
    kwargs = mocks["board"].commit_verdict_surface.await_args.kwargs
    assert kwargs["case_id"] == _CASE_ID
    assert kwargs["verdict"].text == "Вердикт: сначала лечение."
    assert kwargs["draft_ids"] == [601, 602]
    assert await state.get_state() is None  # the dialog is over
    await conductor.shutdown()


async def test_nurse_press_is_refused_with_no_access_toast() -> None:
    mocks = _mocks()
    conductor = _conductor()
    storage = MemoryStorage()
    seen: list[ToolContext] = []
    cb = _cb(from_id=_NURSE_TG)
    with structlog.testing.capture_logs() as logs:
        await _drive(cb, mocks, conductor, storage, seen, commits=True)
    cb.answer.assert_awaited_once_with(text=TopicGroupTemplates.no_access())
    assert not seen  # confirm_turn never ran
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    cb.bot.edit_message_reply_markup.assert_not_awaited()  # keyboard NOT retired
    assert any(e["event"] == "doctor_confirm_refused_no_rights" for e in logs)
    await conductor.shutdown()


async def test_confirm_with_queued_lines_is_skipped_stale() -> None:
    mocks = _mocks()
    conductor = _conductor()
    storage = MemoryStorage()
    seen: list[ToolContext] = []
    # a line is already buffered — the off-handler confirm must skip stale.
    await conductor.queue.push(
        _KEY,
        TopicLine(
            message_id=700,
            from_id=_DOCTOR_TG,
            text="ещё вопрос",
            surface="doctor_operator",
            ts="2026-07-14T10:40:00+05:00",
        ),
    )
    with structlog.testing.capture_logs() as logs:
        await _drive(_cb(), mocks, conductor, storage, seen, commits=True)
    assert not seen  # confirm_turn never ran
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    assert any(e["event"] == "topic_confirm_skipped_stale" for e in logs)
    await conductor.shutdown()


async def test_stale_confirm_re_queues_the_press_and_strips_the_keyboard() -> None:
    # ф6 T15: a ✅ that lands with lines already buffered gets the honest toast,
    # the pressed keyboard pulled, and the press re-queued as an INPUT line so the
    # brain re-presents a fresh confirm — never a ghost commit.
    mocks = _mocks()
    conductor = _conductor()
    storage = MemoryStorage()
    seen: list[ToolContext] = []
    cb = _cb()
    await conductor.queue.push(
        _KEY,
        TopicLine(
            message_id=700, from_id=_DOCTOR_TG, text="ещё вопрос",
            surface="doctor_operator", ts="2026-07-14T10:40:00+05:00",
        ),
    )
    with structlog.testing.capture_logs() as logs:
        await _drive(cb, mocks, conductor, storage, seen, commits=True)
    assert not seen  # confirm_turn never ran
    cb.bot.edit_message_reply_markup.assert_awaited_once()  # keyboard pulled
    assert cb.bot.edit_message_reply_markup.await_args.kwargs["reply_markup"] is None
    queued = await conductor.queue.peek(_KEY, 10)
    assert any(ln.text == SYNTHETIC_CONFIRM_PRESS for ln in queued)
    assert any(e["event"] == "synthetic_confirm_line_enqueued" for e in logs)
    await conductor.shutdown()


async def test_confirm_while_worker_holds_the_lock_is_skipped() -> None:
    mocks = _mocks()
    conductor = _conductor()
    storage = MemoryStorage()
    seen: list[ToolContext] = []
    lock = conductor._rt(_KEY).lock
    await lock.acquire()
    try:
        with structlog.testing.capture_logs() as logs:
            await _drive(_cb(), mocks, conductor, storage, seen, commits=True)
        assert not seen
        assert any(e["event"] == "topic_confirm_skipped_stale" for e in logs)
    finally:
        lock.release()
    await conductor.shutdown()


async def test_tool_context_carries_the_speaker_map() -> None:
    mocks = _mocks()
    conductor = _conductor()
    storage = MemoryStorage()
    seen: list[ToolContext] = []
    await _drive(_cb(), mocks, conductor, storage, seen, commits=True)
    await _wait(lambda: bool(seen))
    assert seen[0].speakers == {601: _DOCTOR_TG}
    assert seen[0].confirmed is True
    await conductor.shutdown()


async def test_a_tool_refusal_changes_nothing_and_keeps_the_dialog_open() -> None:
    mocks = _mocks()
    conductor = _conductor()
    storage = MemoryStorage()
    seen: list[ToolContext] = []
    state = await _drive(_cb(), mocks, conductor, storage, seen, commits=False)
    await _wait(lambda: bool(seen))
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    data = await state.get_data()
    assert data["confirm_body"]  # the screen's payload survives for the retry
    await conductor.shutdown()
