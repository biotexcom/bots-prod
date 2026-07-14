"""ф5 §4.8: ✅ on the confirm screen — the CONFIRMED turn runs the real tool, the
code-set signal is the seatbelt, and only then does the surface change.

A refusal (the tool said no) must leave the dialog exactly where it was: no pin,
no tail, no cleared state — the doctor answers the missing question and presses
✅ again.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.features.dialog.handlers import create_doctor_dialog_router
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import DoctorBoardService
from apps.doctor.services.dialog_service import DoctorDialogService
from libs.flows.brain_dialog import BrainDialogSG
from libs.llm.mcp.registry import ToolContext

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_MODULE = "apps.doctor.features.dialog.handlers"
_GROUP = -100_1
_THREAD = 42
_CASE_ID = 11
_DOCTOR_TG = 500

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
    """The ✅ handler's three deps: the composer, the board service, the manager."""

    def __init__(self, **mocks: Any) -> None:
        super().__init__()
        self._m = mocks

    @provide(scope=Scope.APP)
    def dialog(self) -> DoctorDialogService:
        return DoctorDialogService(
            registry=_REGISTRY,
            case_repo=self._m["case_repo"],
            registry_repo=AsyncMock(),
            checker=AsyncMock(),
            history=AsyncMock(),
            collected=AsyncMock(),
        )

    @provide(scope=Scope.APP)
    def board(self) -> DoctorBoardService:
        return cast(DoctorBoardService, self._m["board"])

    @provide(scope=Scope.APP)
    def manager(self) -> DoctorOperatorProcessManager:
        return cast(DoctorOperatorProcessManager, self._m["manager"])


def _mocks() -> dict[str, Any]:
    case_repo = AsyncMock(spec=DoctorCaseRepository)
    case_repo.by_thread.return_value = DoctorCase(
        id=_CASE_ID,
        contact_id=77,
        doctor_id=10,
        topic_thread_id=_THREAD,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
    )
    return {
        "case_repo": case_repo,
        "board": AsyncMock(spec=DoctorBoardService),
        "manager": AsyncMock(spec=DoctorOperatorProcessManager),
    }


def _cb() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = _DOCTOR_TG
    cb.message.chat.id = _GROUP
    cb.message.message_id = 610
    cb.message.message_thread_id = _THREAD
    cb.bot = AsyncMock()
    cb.answer = AsyncMock()
    return cb


async def _state() -> FSMContext:
    state = FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=_GROUP, user_id=_DOCTOR_TG),
    )
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "case_id": _CASE_ID,
            "contact_id": 77,
            "flow_run_id": "f-1",
            "dialog_msg_ids": [601, 602],
            "confirm_body": "Вердикт: сначала лечение.",
            "confirm_toast": "Записываю вердикт…",
        }
    )
    return state


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


async def _run_confirm(mocks: dict[str, Any], *, tool_commits: bool) -> FSMContext:
    """Drive ✅ with a stubbed `confirm_turn` that mimics the engine: it lets the
    tool run (or refuse) and then calls on_success only when outcome_ok says so."""
    state = await _state()
    container = make_async_container(_Deps(**mocks))
    router = create_doctor_dialog_router()
    handler = _handler(router.callback_query, "on_doctor_confirm")

    async def fake_confirm_turn(
        deps: Any,
        *,
        tool_context: ToolContext,
        outcome_ok: Any,
        on_success: Any,
        log_extra: Any,
    ) -> None:
        if tool_commits:
            # what record_response does on its pass path (Clarify 4)
            tool_context.signals.verdict_committed = True
            tool_context.signals.verdict_kind = "cure_first"
            tool_context.signals.verdict_has_treatment = True
            tool_context.signals.verdict_has_analyses = True
        if await outcome_ok():
            await on_success()

    try:
        async with container() as request:
            with patch(f"{_MODULE}.confirm_turn", fake_confirm_turn):
                await handler(
                    _cb(),
                    state=state,
                    callback_answer=MagicMock(),
                    dishka_container=request,
                )
    finally:
        await container.close()
    return state


async def test_confirm_commits_the_surface_and_closes_the_dialog() -> None:
    mocks = _mocks()
    state = await _run_confirm(mocks, tool_commits=True)

    mocks["board"].commit_verdict_surface.assert_awaited_once()
    kwargs = mocks["board"].commit_verdict_surface.await_args.kwargs
    assert kwargs["case_id"] == _CASE_ID
    assert kwargs["thread_id"] == _THREAD
    verdict = kwargs["verdict"]
    assert verdict.text == "Вердикт: сначала лечение."
    assert verdict.kind == "cure_first"
    assert verdict.has_treatment is True
    assert verdict.has_analyses is True
    assert kwargs["draft_ids"] == [601, 602]
    assert kwargs["actor_id"] == _DOCTOR_TG
    assert await state.get_state() is None  # the dialog is over


async def test_a_tool_refusal_changes_nothing_and_keeps_the_dialog_open() -> None:
    mocks = _mocks()
    state = await _run_confirm(mocks, tool_commits=False)

    mocks["board"].commit_verdict_surface.assert_not_awaited()
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    data = await state.get_data()
    assert data["confirm_body"]  # the screen's payload survives for the retry


async def test_the_confirm_turn_is_the_only_place_the_tool_is_unlocked() -> None:
    mocks = _mocks()
    seen: list[ToolContext] = []

    async def capture(deps: Any, *, tool_context: ToolContext, **_: Any) -> None:
        seen.append(tool_context)

    state = await _state()
    container = make_async_container(_Deps(**mocks))
    handler = _handler(
        create_doctor_dialog_router().callback_query, "on_doctor_confirm"
    )
    try:
        async with container() as request:
            with patch(f"{_MODULE}.confirm_turn", capture):
                await handler(
                    _cb(),
                    state=state,
                    callback_answer=MagicMock(),
                    dishka_container=request,
                )
    finally:
        await container.close()

    assert seen[0].confirmed is True
    assert seen[0].case_id == _CASE_ID  # CODE-supplied, never a model arg
    assert seen[0].contact_id == 77
