"""ф5 §4.4: the doctor's topic talks — a text line in a girl's topic enters the
brain dialog with PLACE / HISTORY / STATE / INPUT, the input speaker-attributed.

The lab-dialog test harness (real FSMContext + a Dishka container of mocks +
`feed_input` patched to capture the prompt)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.features.dialog.handlers import create_doctor_dialog_router
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel, RoundKind
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
    FileRefEntry,
)
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.dialog_service import DoctorDialogService
from libs.doctor_link import CaseBrainFacts, CaseHistoryReader
from libs.lab_link import CollectedSet, CollectedSetReader
from libs.repositories.protocols import ManagerAuthChecker

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_MODULE = "apps.doctor.features.dialog.handlers"
_GROUP = -100_1
_DOCTOR_TG = 500
_THREAD = 42
_CASE_ID = 11
_CONTACT_ID = 77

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


def _case() -> DoctorCase:
    return DoctorCase(
        id=_CASE_ID,
        contact_id=_CONTACT_ID,
        doctor_id=10,
        topic_thread_id=_THREAD,
        pending_question=False,
        last_activity_at=datetime(2026, 7, 14, tzinfo=UTC),
    )


def _snapshot() -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="pp",
            program="surrogate",
            girl_name="Каримова Камила",
            passport_name="Каримова Камила",
            manager="Айнура",
            checklist=["ОАК"],
        ),
        rounds=[
            CaseRound(
                no=1,
                kind=RoundKind.PRIMARY,
                send_id=5,
                file_refs=[FileRefEntry(file_no=3, file_id="f-oak", kind="photo")],
            )
        ],
    )


class _Deps(Provider):
    """The handler's two deps: the REAL composer over mocked repos + the manager."""

    def __init__(self, **mocks: Any) -> None:
        super().__init__()
        self._m = mocks

    @provide(scope=Scope.APP)
    def dialog(self) -> DoctorDialogService:
        return DoctorDialogService(
            registry=_REGISTRY,
            case_repo=self._m["case_repo"],
            registry_repo=self._m["registry_repo"],
            checker=self._m["checker"],
            history=self._m["history"],
            collected=self._m["collected"],
        )

    @provide(scope=Scope.APP)
    def manager(self) -> DoctorOperatorProcessManager:
        return cast(DoctorOperatorProcessManager, self._m["manager"])


def _await_kwargs(feed: AsyncMock) -> dict[str, Any]:
    """The kwargs of the single awaited `feed_input` call (asserted awaited)."""
    assert feed.await_args is not None
    return dict(feed.await_args.kwargs)


def _await_args(feed: AsyncMock) -> tuple[Any, ...]:
    """The positional args of the single awaited `feed_input` call."""
    assert feed.await_args is not None
    return feed.await_args.args


def _mocks() -> dict[str, Any]:
    case_repo = AsyncMock(spec=DoctorCaseRepository)
    case_repo.by_thread.return_value = _case()
    case_repo.read_snapshot.return_value = _snapshot()
    registry_repo = AsyncMock(spec=DoctorRegistryRepository)
    registry_repo.nurse_name.return_value = None
    checker = AsyncMock(spec=ManagerAuthChecker)
    checker.get_by_telegram_id.return_value = None
    history = AsyncMock(spec=CaseHistoryReader)
    history.case_brain_facts.return_value = CaseBrainFacts(
        history="HISTORY:\n2026-07-10 — analyses collected",
        donor_age_gate_open=True,
        age_line_ru="донор по возрасту: открыт (24)",
    )
    collected = AsyncMock(spec=CollectedSetReader)
    collected.collected_set.return_value = CollectedSet(
        send_id=5,
        program="surrogate",
        passport_file_id="pp",
        passport_name="Каримова Камила",
        slots=(),
    )
    return {
        "case_repo": case_repo,
        "registry_repo": registry_repo,
        "checker": checker,
        "history": history,
        "collected": collected,
        "manager": AsyncMock(spec=DoctorOperatorProcessManager),
    }


def _msg(text: str | None = "Ок", *, thread: int | None = _THREAD) -> MagicMock:
    msg = MagicMock()
    msg.text = text
    msg.chat.id = _GROUP
    msg.message_id = 601
    msg.message_thread_id = thread
    msg.from_user.id = _DOCTOR_TG
    msg.bot = AsyncMock()
    msg.reply_to_message = None
    return msg


def _state() -> FSMContext:
    return FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=_GROUP, user_id=_DOCTOR_TG),
    )


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


async def _run_text(
    msg: MagicMock, mocks: dict[str, Any], state: FSMContext | None = None
) -> AsyncMock:
    container: AsyncContainer = make_async_container(_Deps(**mocks))
    router = create_doctor_dialog_router()
    handler = _handler(router.message, "on_doctor_dialog_text")
    try:
        async with container() as request:
            with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
                await handler(msg, state=state or _state(), dishka_container=request)
    finally:
        await container.close()
    return feed


async def test_first_turn_prompt_carries_place_history_state_and_the_speaker() -> None:
    mocks = _mocks()
    with structlog.testing.capture_logs() as logs:
        feed = await _run_text(_msg("Ок"), mocks)

    feed.assert_awaited_once()
    prompt = _await_kwargs(feed)["prompt"]
    assert prompt.startswith(
        "PLACE: Каримова Камила · суррогатное материнство (сурмама)"
    )
    assert "HISTORY:\n2026-07-10 — analyses collected" in prompt
    assert "STATE:\nпрограмма: суррогатное материнство (сурмама)" in prompt
    # §4.18-A1: the input line is attributed — role from the registry, never text
    assert "(врач): Ок" in prompt
    assert "INPUT: [" in prompt

    ctx = _await_kwargs(feed)["tool_context"]
    assert ctx.case_id == _CASE_ID  # CODE-supplied — never a model arg
    assert ctx.contact_id == _CONTACT_ID
    assert ctx.telegram_id == _DOCTOR_TG
    deps = _await_args(feed)[0]
    assert deps.output_language == "ru"
    assert deps.dialog_key == _CASE_ID
    assert deps.target.thread_id == _THREAD
    assert any(e["event"] == "doctor_dialog_started" for e in logs)
    assert any(e["event"] == "doctor_dialog_turn" for e in logs)
    mocks["case_repo"].touch_activity.assert_awaited_once_with(_CASE_ID)


async def test_second_turn_sends_only_the_attributed_input() -> None:
    mocks = _mocks()
    state = _state()
    await _run_text(_msg("Ок"), mocks, state)
    feed = await _run_text(_msg("феррум лек месяц"), mocks, state)
    prompt = _await_kwargs(feed)["prompt"]
    assert "HISTORY:" not in prompt  # rebuilt once, on the first turn (K-6)
    assert prompt.startswith("INPUT: [")
    assert "(врач): феррум лек месяц" in prompt


async def test_general_thread_text_is_ignored() -> None:
    # C26 status quo: no girl-less General dialog in ф5.
    feed = await _run_text(_msg("привет", thread=None), _mocks())
    feed.assert_not_awaited()


async def test_dead_topic_chatter_is_ignored() -> None:
    mocks = _mocks()
    mocks["case_repo"].by_thread.return_value = None
    feed = await _run_text(_msg("что-то"), mocks)
    feed.assert_not_awaited()


async def test_by_thread_is_scoped_to_the_groups_doctors() -> None:
    # Clarify 10: thread ids are unique per GROUP only — the lookup passes the
    # group's doctor ids so the other group's case can never be picked up.
    mocks = _mocks()
    await _run_text(_msg("Ок"), mocks)
    kwargs = mocks["case_repo"].by_thread.await_args.kwargs
    assert kwargs["doctor_ids"] == frozenset({10})


async def test_media_is_logged_and_left_unanswered() -> None:
    container = make_async_container(_Deps(**_mocks()))
    router = create_doctor_dialog_router()
    handler = _handler(router.message, "on_doctor_dialog_media")
    msg = _msg(text=None)
    try:
        async with container():
            with structlog.testing.capture_logs() as logs:
                await handler(msg)
    finally:
        await container.close()
    msg.answer.assert_not_called()
    assert any(e["event"] == "doctor_dialog_media_ignored" for e in logs)
