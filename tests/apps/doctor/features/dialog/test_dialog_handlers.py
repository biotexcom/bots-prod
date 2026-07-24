"""ф5а T6 §4.18-A6: the doctor's text handler is ENQUEUE-ONLY — it resolves the
case, retires live keyboards (A4), and submits the line to the per-topic
conductor. Prompt composition + the brain turn move to the batch runner (T7)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram.fsm.context import FSMContext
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
from libs.files.capture import CaptureResult, FileCaptureService
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.observer_proposals import ObserverProposalsRepo
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.lab_link import CollectedSet, CollectedSetReader
from libs.repositories.protocols import ManagerAuthChecker
from libs.telegram.group_sender import GroupSender
from libs.vision.transcribe import AudioTranscriber
from tests.mock_server.helpers import topic_storage_key

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100_1
_DOCTOR_TG = 500
_THREAD = 42
_CASE_ID = 11
_CONTACT_ID = 77
_BOT_ID = 999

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
        group_db_id=1,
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
    """The handler's two deps: the REAL composer over mocked repos + the mock
    conductor (the handler only enqueues; it never runs the turn)."""

    def __init__(self, **mocks: Any) -> None:
        super().__init__()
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
            registry_repo=self._m["registry_repo"],
            checker=self._m["checker"],
            history=self._m["history"],
            collected=self._m["collected"],
            proposals=proposals,
            delivered=self._m.get("delivered", AsyncMock()),
        )

    @provide(scope=Scope.APP)
    def conductor(self) -> TopicTurnConductor:
        return cast(TopicTurnConductor, self._m["conductor"])

    @provide(scope=Scope.APP)
    def transcriber(self) -> AudioTranscriber:
        return cast(AudioTranscriber, AsyncMock(spec=AudioTranscriber))

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        return cast(FileCaptureService, self._m["capture"])

    @provide(scope=Scope.APP)
    def manager(self) -> DoctorOperatorProcessManager:
        return cast(DoctorOperatorProcessManager, self._m["manager"])

    @provide(scope=Scope.APP)
    def sender(self) -> GroupSender:
        # F2-21 (fix-2 T12): the text + media handlers inject the gateway for
        # the A4 keyboard lift.
        return cast(GroupSender, self._m.get("sender") or AsyncMock(spec=GroupSender))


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
    capture = AsyncMock(spec=FileCaptureService)
    return {
        "case_repo": case_repo,
        "registry_repo": registry_repo,
        "checker": checker,
        "history": history,
        "collected": collected,
        "manager": AsyncMock(spec=DoctorOperatorProcessManager),
        "conductor": AsyncMock(spec=TopicTurnConductor),
        "capture": capture,
    }


def _msg(
    text: str | None = "Ок",
    *,
    thread: int | None = _THREAD,
    reply_from_id: int | None = None,
) -> MagicMock:
    msg = MagicMock()
    msg.text = text
    msg.chat.id = _GROUP
    msg.message_id = 601
    msg.message_thread_id = thread
    msg.from_user.id = _DOCTOR_TG
    msg.bot = AsyncMock()
    msg.bot.id = _BOT_ID
    msg.bot.me.return_value = MagicMock(
        username="lab_helper_bot", first_name="Помощник"
    )
    if reply_from_id is None:
        msg.reply_to_message = None
    else:
        msg.reply_to_message = MagicMock()
        msg.reply_to_message.from_user.id = reply_from_id
        msg.reply_to_message.message_id = 555
        msg.reply_to_message.text = "предыдущее"
    return msg


def _state() -> FSMContext:
    return FSMContext(
        storage=MemoryStorage(), key=topic_storage_key(_GROUP, _THREAD, 1)
    )


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


async def _run_text(
    msg: MagicMock, mocks: dict[str, Any], state: FSMContext | None = None
) -> AsyncMock:
    """Drive the enqueue handler; returns the conductor mock for assertions."""
    container: AsyncContainer = make_async_container(_Deps(**mocks))
    router = create_doctor_dialog_router()
    handler = _handler(router.message, "on_doctor_dialog_text")
    try:
        async with container() as request:
            await handler(msg, state=state or _state(), dishka_container=request)
    finally:
        await container.close()
    return cast(AsyncMock, mocks["conductor"])


async def test_text_line_is_enqueued_not_run() -> None:
    mocks = _mocks()
    conductor = await _run_text(_msg("Ок"), mocks)
    conductor.submit.assert_awaited_once()
    key, line = conductor.submit.await_args.args
    assert key == TopicKey(chat_id=_GROUP, thread_id=_THREAD)
    assert isinstance(line, TopicLine)
    assert line.message_id == 601
    assert line.from_id == _DOCTOR_TG
    assert line.surface == "doctor_operator"


async def test_enqueue_retires_live_keyboards() -> None:
    # F2-21 (fix-2 T12): the A4 lift rides the flood-aware gateway, not a raw
    # bot edit.
    sender = AsyncMock(spec=GroupSender)
    mocks = _mocks() | {"sender": sender}
    state = _state()
    await state.update_data(dialog_msg_ids=[11, 12])
    msg = _msg("Ок")
    await _run_text(msg, mocks, state)
    assert sender.edit_message_reply_markup.await_count == 2
    for call in sender.edit_message_reply_markup.await_args_list:
        assert call.args[2] is None  # (chat_id, message_id, reply_markup=None)
    msg.bot.edit_message_reply_markup.assert_not_awaited()


async def test_line_during_normalizing_still_queues() -> None:
    mocks = _mocks()
    state = _state()
    await state.set_state(BrainDialogSG.normalizing)
    conductor = await _run_text(_msg("Ок"), mocks, state)
    conductor.submit.assert_awaited_once()  # the §1 silent drop is dead


async def test_reply_to_bot_is_urgent() -> None:
    mocks = _mocks()
    conductor = await _run_text(_msg("Ок", reply_from_id=_BOT_ID), mocks)
    assert conductor.submit.await_args.kwargs["urgent"] is True
    # f8b post-work (coverage): the reply reference actually rides the line —
    # the resolution RULE was property-tested but this seam was not.
    line = conductor.submit.await_args.args[1]
    assert line.reply_to_message_id is not None
    assert line.reply_quote is not None


async def test_mention_is_urgent() -> None:
    mocks = _mocks()
    conductor = await _run_text(_msg("@lab_helper_bot что скажешь"), mocks)
    assert conductor.submit.await_args.kwargs["urgent"] is True


async def test_plain_line_is_not_urgent() -> None:
    mocks = _mocks()
    conductor = await _run_text(_msg("Ок"), mocks)
    assert conductor.submit.await_args.kwargs["urgent"] is False


async def test_general_thread_text_is_ignored() -> None:
    # C26 status quo: no girl-less General dialog in ф5.
    mocks = _mocks()
    mocks["case_repo"].by_thread.return_value = None
    conductor = await _run_text(_msg("привет", thread=None), mocks)
    conductor.submit.assert_not_awaited()


async def test_dead_topic_chatter_is_ignored() -> None:
    mocks = _mocks()
    mocks["case_repo"].by_thread.return_value = None
    conductor = await _run_text(_msg("что-то"), mocks)
    conductor.submit.assert_not_awaited()


async def test_by_thread_is_scoped_to_the_groups_doctors() -> None:
    # Clarify 10: thread ids are unique per GROUP only — the lookup passes the
    # group's doctor ids so the other group's case can never be picked up.
    mocks = _mocks()
    await _run_text(_msg("Ок"), mocks)
    kwargs = mocks["case_repo"].by_thread.await_args.kwargs
    assert kwargs["doctor_ids"] == frozenset({10})


async def test_non_file_media_is_logged_and_ignored() -> None:
    # f8b: a content type with NO file (sticker/location) stays log-and-ignore.
    container = make_async_container(_Deps(**_mocks()))
    router = create_doctor_dialog_router()
    handler = _handler(router.message, "on_doctor_dialog_media")
    msg = _msg(text=None)
    msg.voice = None
    msg.video_note = None
    msg.photo = None
    msg.document = None
    msg.video = None
    msg.caption = None
    state = AsyncMock()
    try:
        async with container() as req:
            with structlog.testing.capture_logs() as logs:
                await handler(msg, state=state, dishka_container=req)
    finally:
        await container.close()
    msg.answer.assert_not_called()
    assert any(e["event"] == "doctor_dialog_media_ignored" for e in logs)


async def _run_media(msg: MagicMock, mocks: dict[str, Any]) -> None:
    import asyncio

    from apps.doctor.features.dialog import media as M

    container = make_async_container(_Deps(**mocks))
    router = create_doctor_dialog_router()
    handler = _handler(router.message, "on_doctor_dialog_media")
    try:
        async with container() as req:
            await handler(msg, state=_state(), dishka_container=req)
        # drain the supervised bare-file capture task
        if M._MEDIA_TASKS:
            await asyncio.gather(*list(M._MEDIA_TASKS), return_exceptions=True)
    finally:
        await container.close()


def _bare_doc_msg() -> MagicMock:
    msg = _msg(text=None)
    msg.voice = None
    msg.video_note = None
    msg.photo = None
    msg.video = None
    msg.caption = None
    msg.document = MagicMock(file_id="doc-1", mime_type="application/pdf")
    msg.bot.get_file.return_value = MagicMock(file_id="doc-1")
    msg.bot.download = AsyncMock()
    return msg


async def test_bare_file_becomes_marker_line() -> None:
    # f8b row 18: a bare doctor file → captured + classified → a `[file f{id}]`
    # glance line through the conductor.
    from libs.files.model import FileRecord
    from libs.models.enums import FileCategory, FileSource
    from libs.vision.reader import FileRef

    mocks = _mocks()
    mocks["capture"].capture_and_classify.return_value = CaptureResult(
        FileRef(gs_uri=None, mime="application/pdf", local_path=None, file_id="doc-1"),
        77,
        FileCategory.ANALYSIS_FORM,
    )
    _ = FileRecord  # keep the enum-model import obvious
    await _run_media(_bare_doc_msg(), mocks)
    mocks["capture"].capture_and_classify.assert_awaited_once()
    ck = mocks["capture"].capture_and_classify.await_args.kwargs
    assert ck["source"] is FileSource.DOCTOR
    conductor = cast(AsyncMock, mocks["conductor"])
    conductor.submit.assert_awaited_once()
    line = conductor.submit.await_args.args[1]
    assert line.text == "[file f77] analysis_form"
    assert line.file_id == "doc-1"
    assert line.file_kind == "document"


async def test_bare_file_capture_failure_still_submits_line() -> None:
    # Capture failure degrades to an id-less marker — the thread stays observed.
    mocks = _mocks()
    mocks["capture"].capture_and_classify.side_effect = RuntimeError("cloud down")
    with structlog.testing.capture_logs() as logs:
        await _run_media(_bare_doc_msg(), mocks)
    conductor = cast(AsyncMock, mocks["conductor"])
    conductor.submit.assert_awaited_once()
    line = conductor.submit.await_args.args[1]
    assert line.text == "[file] unclassified"
    assert line.file_id == "doc-1"
    # f8b post-work (coverage parity with the voice twin): the failure PAGES —
    # logger.exception must fire, not just the degraded marker line.
    assert any(e["event"] == "doctor_bare_file_capture_failed" for e in logs)
