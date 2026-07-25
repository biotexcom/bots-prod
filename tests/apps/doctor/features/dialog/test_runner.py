"""ф5а T7: the doctor batch runner — a burst of lines from many writers becomes
ONE brain turn with `#id`-tagged, speaker-attributed INPUT; REBUILD prepends its
preamble; speaker_map + dialog_msg_ids accumulate and cap; a gone case drops."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from fakeredis.aioredis import FakeRedis

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.features.dialog.runner import build_doctor_batch_runner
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
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ObserverProposalsRepo,
    ProposalRaiseSide,
    ProposalStateReader,
)
from libs.flows.topic_turns import (
    BatchInfo,
    TopicKey,
    TopicLine,
    TopicTurnQueue,
    TurnOutcome,
)
from libs.lab_link import CollectedSet, CollectedSetReader
from libs.repositories.protocols import ManagerAuthChecker
from tests.mock_server.helpers import topic_storage_key

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_GROUP = -100_1
_DOCTOR_TG = 500
_NURSE_TG = 600
_THREAD = 42
_CASE_ID = 11
_CONTACT_ID = 77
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


def _line(mid: int, from_id: int, text: str, *, reply: str | None = None) -> TopicLine:
    minute = 32 + (mid % 10)
    return TopicLine(
        message_id=mid,
        from_id=from_id,
        text=text,
        surface="doctor_operator",
        ts=f"2026-07-14T10:{minute:02d}:00+05:00",
        reply_quote=reply,
    )


def _dialog() -> DoctorDialogService:
    case_repo = AsyncMock(spec=DoctorCaseRepository)
    case_repo.by_thread.return_value = _case()
    case_repo.read_snapshot.return_value = _snapshot()
    registry_repo = AsyncMock(spec=DoctorRegistryRepository)

    async def _nurse_name(*, group_db_id: int, telegram_id: int) -> str | None:
        return "Сидорова Анна" if telegram_id == _NURSE_TG else None

    registry_repo.nurse_name.side_effect = _nurse_name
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
    proposals = AsyncMock(spec=ObserverProposalsRepo)
    proposals.pending_for_topic.return_value = []
    proposals.open_relays.return_value = []
    proposals.recent_confirmed_relays.return_value = []
    return DoctorDialogService(
        registry=_REGISTRY,
        case_repo=case_repo,
        registry_repo=registry_repo,
        checker=checker,
        history=history,
        collected=collected,
        proposals=proposals,
        delivered=AsyncMock(),
    )


class _Req:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self._m = mapping
        self.parent_container = None

    async def get(self, t: type) -> Any:
        return self._m[t]


class _FakeContainer:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self._m = mapping

    def __call__(self) -> _FakeContainer:
        return self

    async def __aenter__(self) -> _Req:
        return _Req(self._m)

    async def __aexit__(self, *_a: object) -> bool:
        return False


def _container_with_bot(
    *,
    storage: BaseStorage,
    dialog: DoctorDialogService | None = None,
    case_repo: Any = None,
) -> tuple[_FakeContainer, Any]:
    from aiogram import Bot

    bot = MagicMock(spec=Bot)
    bot.id = 1
    queue = TopicTurnQueue(FakeRedis(decode_responses=True))
    if case_repo is None:
        case_repo = AsyncMock(spec=DoctorCaseRepository)
        case_repo.read_snapshot.return_value = _snapshot()
        case_repo.has_verdict_committed.return_value = False
    proposals = AsyncMock(spec=ObserverProposalsRepo)
    proposals.pending_of_kind.return_value = None
    proposals.insert_raise.return_value = 1
    # F2-53 §4: the runner now lifts/restores pending confirm keyboards — without
    # this default every test would iterate a MagicMock instead of a row list.
    proposals.pending_for_topic.return_value = []
    from libs.telegram.group_sender import GroupSender

    mapping: dict[type, Any] = {
        DoctorDialogService: dialog or _dialog(),
        DoctorOperatorProcessManager: AsyncMock(spec=DoctorOperatorProcessManager),
        DoctorCaseRepository: case_repo,
        Bot: bot,
        BaseStorage: storage,
        TopicTurnQueue: queue,
        ObserverProposalsRepo: proposals,
        ProposalRaiseSide: proposals,
        ProposalStateReader: proposals,
        GroupSender: AsyncMock(spec=GroupSender),
    }
    return _FakeContainer(mapping), bot


def _info(rebuild: int = 0) -> BatchInfo:
    return BatchInfo(waited_s=0.0, rebuild_streak=rebuild)


async def _run(
    container: _FakeContainer,
    lines: tuple[TopicLine, ...],
    info: BatchInfo,
) -> tuple[TurnOutcome, AsyncMock]:
    runner = build_doctor_batch_runner(container)  # type: ignore[arg-type]
    with patch(
        "apps.doctor.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.POSTED),
    ) as rtt:
        outcome = await runner(_KEY, lines, info)
    return outcome, rtt


def _prompt(rtt: AsyncMock) -> str:
    assert rtt.await_args is not None
    return str(rtt.await_args.kwargs["prompt"])


async def test_first_batch_composes_place_history_state_and_tagged_input() -> None:
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    lines = (
        _line(601, _DOCTOR_TG, "Ок"),
        _line(602, _NURSE_TG, "можно", reply="Ок"),
    )
    _outcome, rtt = await _run(container, lines, _info())
    prompt = _prompt(rtt)
    assert prompt.startswith("PLACE: Каримова Камила")
    assert "HISTORY:\n2026-07-10 — analyses collected" in prompt
    assert "STATE:\n" in prompt
    assert "INPUT:\n[" in prompt
    assert " #601] Иванова Наталья (doctor): Ок" in prompt
    assert "#602] Сидорова Анна (nurse): можно (reply to: «Ок»)" in prompt


async def test_batch_stamps_the_designated_presser_on_the_fate_hook() -> None:
    # f8a T3: the runner resolves the case duty doctor and hands it to the fate
    # hook as the finger every decision confirm waits for.
    from libs.flows.observer_proposals import DesignatedPresser

    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    with (
        patch("apps.doctor.features.dialog.runner.build_reply_fate_hook") as build_hook,
        patch(
            "apps.doctor.features.dialog.runner.run_topic_turn",
            AsyncMock(return_value=TurnOutcome.POSTED),
        ),
    ):
        runner = build_doctor_batch_runner(container)  # type: ignore[arg-type]
        await runner(_KEY, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    seams = build_hook.call_args.kwargs["seams"]
    assert seams.decision_presser == DesignatedPresser(
        telegram_id=_DOCTOR_TG, role="doctor", name="Иванова Наталья"
    )
    assert seams.strip_keyboard is not None  # the supersede-strip is wired


async def test_second_batch_is_input_only() -> None:
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    await _run(container, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    _outcome, rtt = await _run(container, (_line(603, _DOCTOR_TG, "ещё"),), _info())
    prompt = _prompt(rtt)
    assert prompt.startswith("INPUT:\n[")
    assert "PLACE:" not in prompt
    assert "HISTORY:" not in prompt


async def test_rebuild_prepends_the_rebuild_line() -> None:
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    _outcome, rtt = await _run(
        container, (_line(601, _DOCTOR_TG, "Ок"),), _info(rebuild=1)
    )
    assert _prompt(rtt).startswith("REBUILD: your previous reply was NOT delivered")


async def test_force_post_passes_no_pending_check() -> None:
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    _outcome, rtt = await _run(
        container, (_line(601, _DOCTOR_TG, "Ок"),), _info(rebuild=3)
    )
    assert rtt.await_args is not None
    assert rtt.await_args.kwargs["pending_input"] is None


async def test_initiator_id_rides_capture_meta_on_both_batches() -> None:
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    _o1, rtt1 = await _run(container, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    assert rtt1.await_args is not None
    deps1 = rtt1.await_args.args[0]
    assert deps1.capture_meta.initiator_id == _DOCTOR_TG
    # a DIFFERENT writer opens the second batch — the FIRST opener stays.
    _o2, rtt2 = await _run(container, (_line(602, _NURSE_TG, "можно"),), _info())
    assert rtt2.await_args is not None
    deps2 = rtt2.await_args.args[0]
    assert deps2.capture_meta.initiator_id == _DOCTOR_TG


async def test_unknown_speaker_line_is_skipped_with_warning() -> None:
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    lines = (
        _line(601, _DOCTOR_TG, "Ок"),
        _line(602, 99999, "я никто"),  # stranger — not in registry/nurses/managers
    )
    with structlog.testing.capture_logs() as logs:
        _outcome, rtt = await _run(container, lines, _info())
    assert "99999" not in _prompt(rtt) and "я никто" not in _prompt(rtt)
    assert any(e["event"] == "doctor_dialog_speaker_unknown" for e in logs)


async def test_gone_case_drops_batch_with_audit_warning() -> None:
    storage = MemoryStorage()
    dialog = _dialog()
    dialog._case_repo.by_thread.return_value = None  # type: ignore[attr-defined]
    container, _bot = _container_with_bot(storage=storage, dialog=dialog)
    with structlog.testing.capture_logs() as logs:
        outcome, _rtt = await _run(container, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    assert outcome is TurnOutcome.DROPPED
    dropped = [e for e in logs if e["event"] == "topic_batch_dropped_no_case"]
    assert dropped and dropped[0]["lines"] == ["Ок"]


async def test_speaker_map_and_dialog_ids_accumulate_and_cap() -> None:
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    # Pre-seed an entered dialog with 499 speaker_map entries.
    seed = FSMContext(storage=storage, key=topic_storage_key(_GROUP, _THREAD, 1))
    from libs.flows.brain_dialog import BrainDialogSG

    await seed.set_state(BrainDialogSG.in_dialog)
    await seed.set_data(
        {
            "case_id": _CASE_ID,
            "contact_id": _CONTACT_ID,
            "first_turn_done": True,
            "flow_run_id": "fid",
            "dialog_msg_ids": list(range(499)),
            "initiator_id": _DOCTOR_TG,
            "speaker_map": {str(i): _DOCTOR_TG for i in range(499)},
        }
    )
    await _run(
        container,
        (_line(601, _DOCTOR_TG, "Ок"), _line(602, _NURSE_TG, "можно")),
        _info(),
    )
    data = await seed.get_data()
    assert len(data["speaker_map"]) == 500  # 499 + 2, capped at newest 500
    # Direction matters (ф5а post-work coverage gap): keep the NEWEST 500, evict
    # the OLDEST — else the B1 citation check can't resolve a fresh verdict line.
    assert "601" in data["speaker_map"] and "602" in data["speaker_map"]
    assert "0" not in data["speaker_map"]  # the oldest seeded entry fell off
    # f8a T6 (clarify #5): human line ids are NOT tracked for cleanup — only bot
    # messages are (via append_dialog_msgs); the seed carries forward unchanged.
    assert 601 not in data["dialog_msg_ids"] and 602 not in data["dialog_msg_ids"]
    assert data["dialog_msg_ids"] == list(range(499))


async def test_runner_tracks_only_bot_messages_for_cleanup() -> None:
    # f8a T6 (clarify #5, design §4.3): ✅/◀ cleanup must never delete what humans
    # typed — a human line id stays ONLY in speaker_map (citation), never in
    # dialog_msg_ids (the delete list).
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    state = FSMContext(storage=storage, key=topic_storage_key(_GROUP, _THREAD, 1))
    await _run(container, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    data = await state.get_data()
    assert 601 not in data["dialog_msg_ids"]
    assert "601" in data["speaker_map"]


async def test_runner_lifts_then_restores_on_silent_outcome() -> None:
    # F2-53 §4: lift before the turn; SILENT (meaning unchanged) → the button
    # returns to the pending confirm.
    from libs.flows.group_confirm import group_confirm_keyboard
    from libs.telegram.group_sender import GroupSender

    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    sender = container._m[GroupSender]
    reader = container._m[ProposalStateReader]
    row = MagicMock()
    row.proposal_msg_id = 55
    row.kind = ObserverProposalKind.VERDICT
    reader.pending_for_topic.return_value = [row]
    runner = build_doctor_batch_runner(container)  # type: ignore[arg-type]
    with patch(
        "apps.doctor.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.SILENT),
    ):
        await runner(_KEY, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    calls = sender.edit_message_reply_markup.await_args_list
    assert calls[0].args == (_GROUP, 55, None)  # lift before the turn
    assert calls[-1].args == (_GROUP, 55, group_confirm_keyboard())  # restore


async def test_runner_keeps_buttons_lifted_on_failed_outcome() -> None:
    # Clarify 5: FAILED → the retry turn owns the restore; buttons stay lifted.
    from libs.flows.group_confirm import group_confirm_keyboard
    from libs.telegram.group_sender import GroupSender

    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    sender = container._m[GroupSender]
    reader = container._m[ProposalStateReader]
    row = MagicMock()
    row.proposal_msg_id = 55
    row.kind = ObserverProposalKind.VERDICT
    reader.pending_for_topic.return_value = [row]
    runner = build_doctor_batch_runner(container)  # type: ignore[arg-type]
    with patch(
        "apps.doctor.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.FAILED),
    ):
        await runner(_KEY, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    restored = [
        c
        for c in sender.edit_message_reply_markup.await_args_list
        if c.args[2] == group_confirm_keyboard()
    ]
    assert restored == []


async def test_runner_passes_speaker_map_ids_as_reply_targets() -> None:
    # F2-12: the doctor's known-id set is the speaker map (incl. this batch).
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    _outcome, rtt = await _run(
        container,
        (_line(601, _DOCTOR_TG, "Ок"), _line(602, _NURSE_TG, "можно")),
        _info(),
    )
    deps = rtt.await_args.args[0]
    assert deps.observer_seam is not None
    assert {601, 602} <= deps.observer_seam.reply_targets


async def test_runner_confirm_files_resolves_evidence_pairs() -> None:
    # F2-53 §3: the confirm's subject files — FACTS evidence_file_nos resolved
    # through the case snapshot (file_no=3 → ("f-oak", "photo") in _snapshot()).
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    _outcome, rtt = await _run(container, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    deps = rtt.await_args.args[0]
    resolver = deps.observer_seam.confirm_files
    assert resolver is not None
    pairs = await resolver('{"evidence_file_nos": [3]}')
    assert pairs == [("f-oak", "photo")]
