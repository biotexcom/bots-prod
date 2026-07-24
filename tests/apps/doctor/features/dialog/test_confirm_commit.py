"""f7 §4.5: ✅ on a proposal — commit-what-is-on-screen. The press resolves the
pending proposal ROW (FSM stash → latest-pending fallback), gates DECISION kinds
by the rights matrix (relays are not gated — Clarify 6), then runs the press
body under the topic lock via `run_exclusive` (a racing line waits, never
voids). Every outcome writes its fate; a stale row strips and logs."""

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
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.features.dialog.handlers import create_doctor_dialog_router
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import DoctorBoardService
from apps.doctor.services.dialog_service import DoctorDialogService
from apps.doctor.services.relay_executor import RelayExecutor
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ObserverProposalsRepo,
    PresserCriterion,
    ProposalConfidence,
    ProposalFate,
    ProposalPressSide,
    ProposalRaiseSide,
    ProposalRow,
    ProposalStateReader,
    ProposalSweepSide,
)
from libs.flows.topic_turns import (
    TopicKey,
    TopicLine,
    TopicTurnConductor,
    TopicTurnQueue,
)
from libs.llm.mcp.registry import ToolContext
from libs.telegram.group_sender import GroupSender
from libs.templates.observer import ObserverTemplates
from libs.templates.topic_group import TopicGroupTemplates
from tests.mock_server.helpers import topic_storage_key

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_MODULE = "apps.doctor.features.dialog.handlers"
_GROUP = -100_1
_THREAD = 42
_CASE_ID = 11
_PID = 900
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


def _row(
    pid: int = _PID,
    *,
    kind: ObserverProposalKind = ObserverProposalKind.VERDICT,
    fate: ProposalFate | None = None,
    payload: dict[str, Any] | None = None,
) -> ProposalRow:
    return ProposalRow(
        id=pid,
        contact_id=77,
        surface="doctor_1st",
        chat_id=_GROUP,
        thread_id=_THREAD,
        kind=kind,
        confidence=ProposalConfidence.CONFIDENT,
        summary="s",
        payload=payload if payload is not None else {"body": "Вердикт"},
        trigger_span=None,
        brain_version="abc",
        model="sonnet",
        proposal_msg_id=610,
        fate=fate,
        fate_at=None,
        fate_actor_id=None,
        fate_actor_role=None,
        edit_diff=None,
        superseded_by=None,
        wrong_role_presses=0,
        effect_event_id=None,
        relay=None,
        created_at=None,
    )


class _Deps(Provider):
    def __init__(self, *, conductor: TopicTurnConductor, **mocks: Any) -> None:
        super().__init__()
        self._conductor = conductor
        self._m = mocks

    @provide(scope=Scope.APP)
    def dialog(self) -> DoctorDialogService:
        obs = AsyncMock(spec=ObserverProposalsRepo)
        obs.pending_for_topic.return_value = []
        obs.open_relays.return_value = []
        obs.recent_confirmed_relays.return_value = []
        return DoctorDialogService(
            registry=_REGISTRY,
            case_repo=self._m["case_repo"],
            registry_repo=self._m["registry_repo"],
            checker=AsyncMock(),
            history=AsyncMock(),
            collected=AsyncMock(),
            proposals=obs,
            delivered=AsyncMock(),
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

    @provide(scope=Scope.APP)
    def proposals(
        self,
    ) -> AnyOf[
        ObserverProposalsRepo,
        ProposalRaiseSide,
        ProposalPressSide,
        ProposalStateReader,
        ProposalSweepSide,
    ]:
        return cast(ObserverProposalsRepo, self._m["proposals"])

    @provide(scope=Scope.APP)
    def relay_executor(self) -> RelayExecutor:
        return cast(RelayExecutor, self._m["relay_executor"])

    @provide(scope=Scope.APP)
    def group_sender(self) -> GroupSender:
        # fix-1 F2-21: the confirm path hands the engine the flood-aware
        # gateway, so the container must serve one.
        return cast(GroupSender, self._m.get("group_sender") or AsyncMock())


def _conductor() -> TopicTurnConductor:
    return TopicTurnConductor(TopicTurnQueue(FakeRedis(decode_responses=True)))


def _designated_row(**kw: Any) -> ProposalRow:
    """A decision row already stamped with the duty-doctor designated presser."""
    from dataclasses import replace

    return replace(
        _row(**kw),
        designated_presser_id=_DOCTOR_TG,
        designated_presser_role="doctor",
        designated_presser_name="Иванова Наталья",
        presser_criterion=PresserCriterion.DOCTOR_DECISION,
    )


def _mocks(*, row: ProposalRow | None = None) -> dict[str, Any]:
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
    proposals = AsyncMock(spec=ObserverProposalsRepo)
    resolved = row if row is not None else _row()
    proposals.get.return_value = resolved
    proposals.pending_by_msg_id.return_value = resolved
    proposals.latest_pending.return_value = resolved
    proposals.chain_first_payload.return_value = dict(resolved.payload)
    relay_executor = AsyncMock(spec=RelayExecutor)
    relay_executor.execute.return_value = True
    registry_repo = AsyncMock()
    registry_repo.nurse_id_of_group.return_value = None

    async def _is_nurse(*, group_db_id: int, telegram_id: int) -> bool:
        return telegram_id == _NURSE_TG

    registry_repo.is_nurse_of_group.side_effect = _is_nurse
    return {
        "case_repo": case_repo,
        "board": AsyncMock(spec=DoctorBoardService),
        "manager": AsyncMock(spec=DoctorOperatorProcessManager),
        "proposals": proposals,
        "relay_executor": relay_executor,
        "registry_repo": registry_repo,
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
            "dialog_msg_ids": [601, 610],
            "confirm_body": "Вердикт: сначала лечение.",
            "confirm_toast": "Записываю вердикт…",
            "initiator_id": _DOCTOR_TG,
            "speaker_map": {"601": _DOCTOR_TG},
            "pending_proposal_id": _PID,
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
        silent_failure: bool = False,
        on_failure: Any = None,
    ) -> None:
        seen.append(tool_context)
        if commits:
            tool_context.signals.verdict_committed = True
            tool_context.signals.verdict_kind = "cure_first"
            tool_context.signals.verdict_has_treatment = True
            tool_context.signals.verdict_has_analyses = True
        if await outcome_ok():
            await on_success()
        elif on_failure is not None:
            await on_failure("timeout")  # f8a: a failed press stashes its category

    return fake_confirm_turn


def _fake_confirm_decision(seen: list[ToolContext]) -> Any:
    """A confirm-turn stub that commits a NON-verdict decision (repeat-entry /
    program-switch) — sets `decision_committed`, never `verdict_committed`."""

    async def fake(
        deps: Any,
        *,
        tool_context: ToolContext,
        outcome_ok: Any,
        on_success: Any,
        log_extra: Any,
        silent_failure: bool = False,
        on_failure: Any = None,
    ) -> None:
        seen.append(tool_context)
        tool_context.signals.decision_committed = True
        if await outcome_ok():
            await on_success()

    return fake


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
            # the press body runs OFF-handler — let the spawned task settle.
            await asyncio.sleep(0.05)
    return state


async def test_press_resolves_pending_row_and_runs_confirm_under_lock() -> None:
    mocks = _mocks()
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb()
    state = await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["board"].commit_verdict_surface.await_count > 0)
    # gate resolves by the PRESSED message id; the under-lock re-check uses get()
    mocks["proposals"].pending_by_msg_id.assert_awaited_once_with(_GROUP, _THREAD, 610)
    assert mocks["proposals"].get.await_count == 1
    mocks["proposals"].get.assert_awaited_with(_PID)
    kwargs = mocks["board"].commit_verdict_surface.await_args.kwargs
    assert kwargs["case_id"] == _CASE_ID
    assert kwargs["verdict"].text == "Вердикт: сначала лечение."
    # Owner revision 2026-07-18: the whole screen (601 + pressed 610) left the
    # group AT the press; the record is a fresh post (no record_msg_id).
    assert "record_msg_id" not in kwargs
    assert cb.bot.delete_messages.await_args.args == (_GROUP, [601, 610])
    assert seen and seen[0].confirmed is True
    assert await state.get_state() is None  # the dialog is over
    await conductor.shutdown()


async def test_on_success_passes_evidence_pairs() -> None:
    # f8b §4.9: the confirm's `evidence_file_nos` resolve to (file_id, kind)
    # pairs and reach commit_verdict_surface for the record's album.
    from apps.doctor.models.snapshot import (
        CaseHeader,
        CaseRound,
        DoctorCaseSnapshot,
        FileRefEntry,
    )

    mocks = _mocks(row=_designated_row(kind=ObserverProposalKind.VERDICT))
    mocks["case_repo"].read_snapshot.return_value = DoctorCaseSnapshot(
        header=CaseHeader(passport_file_id="pp", program="surrogate", girl_name="К"),
        rounds=[
            CaseRound(
                no=1,
                kind="primary",
                send_id=5,
                file_refs=[FileRefEntry(file_no=3, file_id="ev-3", kind="photo")],
            )
        ],
    )
    conductor = _conductor()
    seen: list[ToolContext] = []
    state = FSMContext(
        storage=MemoryStorage(), key=topic_storage_key(_GROUP, _THREAD, 1)
    )
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "case_id": _CASE_ID,
            "contact_id": 77,
            "flow_run_id": "f-1",
            "dialog_msg_ids": [601, 610],
            "confirm_body": "Вердикт: не годна.",
            "confirm_facts": '{"kind": "verdict", "evidence_file_nos": [3]}',
            "initiator_id": _DOCTOR_TG,
            "speaker_map": {"601": _DOCTOR_TG},
            "pending_proposal_id": _PID,
        }
    )
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_confirm")
    cb = _cb()
    async with container() as request:
        with patch(f"{_MODULE}.confirm_turn", _fake_confirm(seen, commits=True)):
            await handler(
                cb, state=state, callback_answer=MagicMock(), dishka_container=request
            )
            await _wait(lambda: mocks["board"].commit_verdict_surface.await_count > 0)
    kwargs = mocks["board"].commit_verdict_surface.await_args.kwargs
    assert kwargs["evidence"] == [("ev-3", "photo")]
    await conductor.shutdown()


async def test_press_delete_includes_evidence_album_ids() -> None:
    # f8b §4.9 (grill 10): the topic's tracked evidence-album ids (incl. a
    # superseded draft's) are deleted WITH the screen — one cleanup home.
    mocks = _mocks(row=_row(kind=ObserverProposalKind.REPEAT_ENTRY))
    mocks["proposals"].album_ids_for_topic.return_value = [701, 702]
    conductor = _conductor()
    seen: list[ToolContext] = []
    state = await _state(MemoryStorage())  # dialog_msg_ids [601, 610]
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_confirm")
    cb = _cb()
    async with container() as request:
        with patch(f"{_MODULE}.confirm_turn", _fake_confirm_decision(seen)):
            await handler(
                cb, state=state, callback_answer=MagicMock(), dishka_container=request
            )
            await asyncio.sleep(0.05)
    assert cb.bot.delete_messages.await_args.args == (_GROUP, [601, 610, 701, 702])
    await conductor.shutdown()


async def test_repeat_entry_success_deletes_all_including_pressed_confirm() -> None:
    # f8a §4.3 (R3): a non-verdict decision leaves NOTHING bot-authored — the
    # pressed confirm (610) is deleted TOO, unlike a verdict (edited-in-place).
    mocks = _mocks(row=_row(kind=ObserverProposalKind.REPEAT_ENTRY))
    conductor = _conductor()
    seen: list[ToolContext] = []
    state = await _state(MemoryStorage())  # dialog_msg_ids [601, 610]
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_confirm")
    cb = _cb()
    with structlog.testing.capture_logs() as logs:
        async with container() as request:
            with patch(f"{_MODULE}.confirm_turn", _fake_confirm_decision(seen)):
                await handler(
                    cb,
                    state=state,
                    callback_answer=MagicMock(),
                    dishka_container=request,
                )
                await asyncio.sleep(0.05)
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    assert cb.bot.delete_messages.await_args.args == (_GROUP, [601, 610])
    assert any(e["event"] == "observer_confirmation_deleted" for e in logs)
    await conductor.shutdown()


async def test_confirm_failure_closes_dialog_silently() -> None:
    # Owner revision 2026-07-18: the screen is gone (delete-at-press) — a failed
    # recording CLOSES the dialog (no banner, no fate); the error topic pages.
    mocks = _mocks()
    conductor = _conductor()
    seen: list[ToolContext] = []
    state = await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=False)
    await _wait(lambda: bool(seen))
    await asyncio.sleep(0.05)  # settle the failure-cleanup path
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    mocks["proposals"].set_fate.assert_not_awaited()
    assert await state.get_state() is None  # cleanup closed the dialog
    await conductor.shutdown()


async def test_relay_failure_pages_error_topic() -> None:
    # Owner revision 2026-07-18: no stash, no retry surface — the exception log
    # (ERROR) pages the topic; the pending row stays for the manual replay.
    row = _row(kind=ObserverProposalKind.RELAY_OUT)
    mocks = _mocks(row=row)
    mocks["relay_executor"].execute.side_effect = RuntimeError("timed out")
    conductor = _conductor()
    seen: list[ToolContext] = []
    with structlog.testing.capture_logs() as logs:
        await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=False)
        await _wait(
            lambda: any(e["event"] == "observer_relay_execute_failed" for e in logs)
        )
    failed = next(e for e in logs if e["event"] == "observer_relay_execute_failed")
    assert failed["log_level"] == "error"
    mocks["proposals"].set_fate.assert_not_awaited()
    await conductor.shutdown()


async def test_press_on_missing_or_fated_row_strips_and_logs_stale() -> None:
    mocks = _mocks(row=_row(fate=ProposalFate.SUPERSEDED))
    mocks["proposals"].pending_by_msg_id.return_value = None
    mocks["proposals"].latest_pending.return_value = None
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb()
    with structlog.testing.capture_logs() as logs:
        await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    assert not seen  # confirm_turn never ran
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    cb.bot.edit_message_reply_markup.assert_awaited_once()  # keyboard stripped
    assert cb.bot.edit_message_reply_markup.await_args.kwargs["reply_markup"] is None
    assert any(e["event"] == "observer_confirm_stale_row" for e in logs)
    await conductor.shutdown()


async def test_body_recheck_drops_row_resolved_between_gate_and_lock() -> None:
    # Post-work CR: two presses can both pass the gate before either body runs;
    # the body must re-resolve UNDER the lock and drop when the fate is set.
    row = _row(kind=ObserverProposalKind.RELAY_OUT)
    mocks = _mocks(row=row)
    # gate resolves the pending row by message id; the under-lock re-check (get)
    # then finds it already fated → the body drops, never re-sends.
    mocks["proposals"].get.return_value = _row(
        kind=ObserverProposalKind.RELAY_OUT, fate=ProposalFate.CONFIRMED
    )
    conductor = _conductor()
    seen: list[ToolContext] = []
    with structlog.testing.capture_logs() as logs:
        await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=False)
    mocks["relay_executor"].execute.assert_not_awaited()  # never re-sent
    assert any(e["event"] == "observer_press_already_resolved" for e in logs)
    await conductor.shutdown()


async def test_body_recheck_drops_decision_resolved_between_gate_and_lock() -> None:
    row = _row(kind=ObserverProposalKind.VERDICT)
    mocks = _mocks(row=row)
    # the under-lock re-check (get) finds the row already fated → body drops.
    mocks["proposals"].get.return_value = _row(
        kind=ObserverProposalKind.VERDICT, fate=ProposalFate.CONFIRMED
    )
    conductor = _conductor()
    seen: list[ToolContext] = []
    await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=True)
    assert not seen  # confirm_turn never ran a second commit turn
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    await conductor.shutdown()


async def test_relay_executor_failure_is_paged_not_swallowed() -> None:
    # Post-work CR: a mid-flight executor failure pages the error topic with
    # the relay identity instead of dying as a generic task error; the press
    # body must not crash the conductor task.
    row = _row(kind=ObserverProposalKind.RELAY_OUT)
    mocks = _mocks(row=row)
    mocks["relay_executor"].execute.side_effect = RuntimeError("db blip")
    conductor = _conductor()
    seen: list[ToolContext] = []
    with structlog.testing.capture_logs() as logs:
        await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=False)
    assert any(e["event"] == "observer_relay_execute_failed" for e in logs)
    assert not any(e["event"] == "topic_turns_task_failed" for e in logs)
    await conductor.shutdown()


async def test_wrong_clinic_presser_gets_named_toast() -> None:
    # f8a §4.1: the nurse is a clinic member but not the designated presser — a
    # VERDICT press by her gets the NAMED «who may press» toast + a wrong-role bump.
    mocks = _mocks(row=_designated_row())
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb(from_id=_NURSE_TG)
    with structlog.testing.capture_logs() as logs:
        await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    cb.answer.assert_awaited_once_with(
        text=ObserverTemplates.press_owner_toast("Иванова Наталья")
    )
    mocks["proposals"].bump_wrong_role.assert_awaited_once_with(_PID)
    assert not seen
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    assert any(e["event"] == "observer_press_owner_refused" for e in logs)
    await conductor.shutdown()


async def test_decision_with_no_resolvable_presser_fails_closed() -> None:
    # Post-work reviewer CRITICAL pinned: a decision row with NULL presser
    # columns whose case duty ALSO resolves to nothing (registry mis-seed /
    # roster rotation) must REFUSE + page — never fall through to an ungated
    # commit (the old code returned (row, None, kind) and committed).
    mocks = _mocks()  # _row() has NULL designated-presser columns
    empty_registry = DoctorRegistry(groups=_REGISTRY.groups, duties=())
    conductor = _conductor()
    state = await _state(MemoryStorage())
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    # a registry with NO duty rows → designated_presser_for → None
    handler = _handler("on_doctor_confirm")
    cb = _cb()
    seen: list[ToolContext] = []
    with (
        patch.object(type(_REGISTRY), "duty_row_for", return_value=None),
        patch.object(type(_REGISTRY), "duty_for", return_value=None),
        patch.object(type(_REGISTRY), "duty_row_for_doctor", return_value=None),
        structlog.testing.capture_logs() as logs,
    ):
        async with container() as request:
            with patch(f"{_MODULE}.confirm_turn", _fake_confirm(seen, commits=True)):
                await handler(
                    cb,
                    state=state,
                    callback_answer=MagicMock(),
                    dishka_container=request,
                )
                await asyncio.sleep(0.05)
    assert not seen  # the confirm body never ran
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    refused = [
        e for e in logs if e["event"] == "observer_press_refused_no_designated_presser"
    ]
    assert refused and refused[0]["log_level"] == "error"  # pages the topic
    assert empty_registry.duties == ()  # (fixture sanity)
    await conductor.shutdown()


async def test_stranger_still_gets_no_access_toast() -> None:
    # A non-member (manager/stranger) gets the standard no-access toast, never
    # the named one (which would leak the duty doctor's name).
    mocks = _mocks(row=_designated_row())
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb(from_id=999_999)
    with structlog.testing.capture_logs() as logs:
        await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    cb.answer.assert_awaited_once_with(text=TopicGroupTemplates.no_access())
    mocks["proposals"].bump_wrong_role.assert_awaited_once_with(_PID)
    assert not seen
    assert any(e["event"] == "observer_confirm_refused_no_rights" for e in logs)
    await conductor.shutdown()


async def test_legacy_null_presser_decision_falls_back_to_duty_doctor() -> None:
    # A legacy decision row with NULL presser columns falls back to the case duty
    # doctor — she presses and it commits.
    mocks = _mocks()  # plain VERDICT row, no designated columns
    conductor = _conductor()
    seen: list[ToolContext] = []
    await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["board"].commit_verdict_surface.await_count > 0)
    assert seen and seen[0].confirmed is True
    await conductor.shutdown()


async def test_outdated_message_press_toasts_and_strips() -> None:
    # A press on a superseded message (its keyboard was never stripped) while a
    # DIFFERENT proposal is pending: strip the pressed keyboard + outdated toast.
    mocks = _mocks()
    mocks["proposals"].pending_by_msg_id.return_value = None  # 555 is no proposal
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb()
    cb.message.message_id = 555
    with structlog.testing.capture_logs() as logs:
        await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    cb.answer.assert_awaited_once_with(text=ObserverTemplates.outdated_toast())
    cb.bot.edit_message_reply_markup.assert_awaited_once()
    assert not seen
    assert any(e["event"] == "observer_outdated_press" for e in logs)
    await conductor.shutdown()


async def test_side_by_side_pending_press_resolves_by_message_id() -> None:
    # Amendment 1: a pending VERDICT and a pending RELAY_OUT coexist; pressing the
    # relay's message resolves the RELAY row (no outdated toast, executor runs).
    relay = _row(kind=ObserverProposalKind.RELAY_OUT)
    mocks = _mocks(row=relay)
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb()
    cb.message.message_id = 611  # the relay proposal's own message
    await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["relay_executor"].execute.await_count > 0)
    assert not seen  # never the verdict confirm turn
    cb.answer.assert_awaited()  # the flash toast, NOT the outdated one
    assert cb.answer.await_args.kwargs.get("text") != ObserverTemplates.outdated_toast()
    await conductor.shutdown()


async def test_relay_row_press_gated_by_author() -> None:
    # f8a §4.1: a RELAY_OUT row stamped with author 800 refuses a press by the
    # duty doctor (500) — she is a clinic member, so the named toast.
    from dataclasses import replace

    row = replace(
        _row(kind=ObserverProposalKind.RELAY_OUT),
        designated_presser_id=800,
        designated_presser_role="manager",
        designated_presser_name="Айнура",
    )
    mocks = _mocks(row=row)
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb()  # the duty doctor (500), a clinic member but not the author
    await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    cb.answer.assert_awaited_once_with(
        text=ObserverTemplates.press_owner_toast("Айнура")
    )
    mocks["relay_executor"].execute.assert_not_awaited()
    mocks["proposals"].bump_wrong_role.assert_awaited_once()
    await conductor.shutdown()


async def test_legacy_null_presser_relay_stays_ungated() -> None:
    # A RELAY_OUT row with NULL presser columns (pre-f8a) stays ungated — any
    # admitted member's press runs the executor.
    row = _row(kind=ObserverProposalKind.RELAY_OUT)
    mocks = _mocks(row=row)
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb(from_id=_NURSE_TG)
    await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["relay_executor"].execute.await_count > 0)
    assert not seen
    mocks["proposals"].bump_wrong_role.assert_not_awaited()
    kw = mocks["relay_executor"].execute.await_args.kwargs
    assert kw["row"] is row and kw["presser_id"] == _NURSE_TG
    await conductor.shutdown()


async def test_press_with_buffered_lines_still_commits() -> None:
    # Locked rule 5: no queue pre-checks — a racing line waits for the lock, the
    # press commits what is on screen; the observer supersedes later.
    mocks = _mocks()
    conductor = _conductor()
    seen: list[ToolContext] = []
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
    await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["board"].commit_verdict_surface.await_count > 0)
    assert seen and seen[0].confirmed is True
    await conductor.shutdown()


async def test_decision_success_writes_confirmed_fate() -> None:
    mocks = _mocks()  # chain-first payload == the row payload
    conductor = _conductor()
    seen: list[ToolContext] = []
    await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["proposals"].set_fate.await_count > 0)
    args = mocks["proposals"].set_fate.await_args
    assert args.args == (_PID, ProposalFate.CONFIRMED)
    assert args.kwargs["actor_id"] == _DOCTOR_TG
    assert args.kwargs["actor_role"] == "doctor"
    await conductor.shutdown()


async def test_decision_success_writes_edited_confirmed_with_diff() -> None:
    # Clarify 14: the committed payload differs from the chain head → the fate
    # is edited_confirmed and edit_diff carries {first, final}.
    mocks = _mocks()
    mocks["proposals"].chain_first_payload.return_value = {"body": "Первый вариант"}
    conductor = _conductor()
    seen: list[ToolContext] = []
    await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["proposals"].set_fate.await_count > 0)
    args = mocks["proposals"].set_fate.await_args
    assert args.args == (_PID, ProposalFate.EDITED_CONFIRMED)
    assert args.kwargs["edit_diff"] == {
        "first": {"body": "Первый вариант"},
        "final": {"body": "Вердикт"},
    }
    await conductor.shutdown()


async def test_cancel_writes_cancelled_fate() -> None:
    mocks = _mocks()
    conductor = _conductor()
    state = await _state(MemoryStorage())
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_cancel")
    cb = _cb()
    async with container() as request:
        await handler(
            cb, state=state, callback_answer=MagicMock(), dishka_container=request
        )
        # the fate write runs OFF-handler under the topic lock — let it settle
        await _wait(lambda: mocks["proposals"].set_fate.await_count > 0)
    args = mocks["proposals"].set_fate.await_args
    assert args.args == (_PID, ProposalFate.CANCELLED)
    assert args.kwargs["actor_id"] == _DOCTOR_TG
    # Delete-at-press: the screen (601 + pressed 610) left the group immediately.
    assert cb.bot.delete_messages.await_args.args == (_GROUP, [601, 610])
    assert await state.get_state() is None
    await conductor.shutdown()


async def test_cancel_after_committed_confirm_is_a_noop() -> None:
    # Post-work reviewer BLOCKER pinned: a ◀ that raced an in-flight ✅ waits on
    # the topic lock; when the row is already fated it cancels NOTHING (no
    # CANCELLED overwrite, no double-close of the dialog).
    from dataclasses import replace

    mocks = _mocks()
    fated = replace(_row(), fate=ProposalFate.CONFIRMED)
    mocks["proposals"].get.return_value = fated  # the under-lock re-resolve
    conductor = _conductor()
    state = await _state(MemoryStorage())
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_cancel")
    cb = _cb()
    with structlog.testing.capture_logs() as logs:
        async with container() as request:
            await handler(
                cb, state=state, callback_answer=MagicMock(), dishka_container=request
            )
            await _wait(
                lambda: any(
                    e["event"] == "observer_press_already_resolved" for e in logs
                )
            )
    mocks["proposals"].set_fate.assert_not_awaited()
    # the dialog state is left for the ✅ body's own cleanup — not double-cleared
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    await conductor.shutdown()


async def test_cancel_by_wrong_presser_refused_dialog_intact() -> None:
    # f8a §4.1: ◀ shares the same rights GATE as ✅ — a wrong presser's cancel is
    # refused, nothing is fated, the dialog stays open.
    mocks = _mocks(row=_designated_row())
    conductor = _conductor()
    state = await _state(MemoryStorage())
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_cancel")
    cb = _cb(from_id=_NURSE_TG)
    async with container() as request:
        await handler(
            cb, state=state, callback_answer=MagicMock(), dishka_container=request
        )
    mocks["proposals"].set_fate.assert_not_awaited()
    mocks["proposals"].bump_wrong_role.assert_awaited_once_with(_PID)
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    await conductor.shutdown()


async def test_edit_by_legal_presser_is_silent() -> None:
    # ✏️ toast is REMOVED (locked rule 11) — a legal presser's edit is a silent
    # no-op; the middleware auto-answers.
    mocks = _mocks()
    conductor = _conductor()
    state = await _state(MemoryStorage())
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_edit")
    cb = _cb()
    async with container() as request:
        await handler(
            cb, state=state, callback_answer=MagicMock(), dishka_container=request
        )
    cb.answer.assert_not_awaited()
    mocks["proposals"].bump_wrong_role.assert_not_awaited()
    await conductor.shutdown()


async def test_edit_by_wrong_presser_toasts() -> None:
    # ✏️ shares the same rights GATE as ✅ — a wrong presser's edit gets the named toast.
    mocks = _mocks(row=_designated_row())
    conductor = _conductor()
    state = await _state(MemoryStorage())
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_edit")
    cb = _cb(from_id=_NURSE_TG)
    async with container() as request:
        await handler(
            cb, state=state, callback_answer=MagicMock(), dishka_container=request
        )
    cb.answer.assert_awaited_once_with(
        text=ObserverTemplates.press_owner_toast("Иванова Наталья")
    )
    mocks["proposals"].bump_wrong_role.assert_awaited_once_with(_PID)
    await conductor.shutdown()


async def test_tool_context_carries_the_speaker_map() -> None:
    mocks = _mocks()
    conductor = _conductor()
    seen: list[ToolContext] = []
    await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: bool(seen))
    assert seen[0].speakers == {601: _DOCTOR_TG}
    assert seen[0].confirmed is True
    await conductor.shutdown()


async def test_a_tool_refusal_writes_no_fate_and_closes_the_dialog() -> None:
    # Owner revision 2026-07-18: the screen left at the press, so a refusal has
    # nothing to return to — the failure cleanup closes the dialog; the pending
    # row (fate NULL) stays in the DB for the manual owner operation.
    mocks = _mocks()
    conductor = _conductor()
    seen: list[ToolContext] = []
    state = await _drive(_cb(), mocks, conductor, MemoryStorage(), seen, commits=False)
    await _wait(lambda: bool(seen))
    await asyncio.sleep(0.05)  # settle the failure-cleanup path
    mocks["board"].commit_verdict_surface.assert_not_awaited()
    mocks["proposals"].set_fate.assert_not_awaited()  # no fate on a refusal
    assert await state.get_state() is None
    await conductor.shutdown()


async def test_cancel_delete_includes_evidence_album_ids() -> None:
    # f8b post-work (coverage twin of the ✅ test above): the ◀ cancel path
    # merges the topic's tracked album ids into its delete too.
    mocks = _mocks()
    mocks["proposals"].album_ids_for_topic.return_value = [701, 702]
    conductor = _conductor()
    state = await _state(MemoryStorage())
    container = make_async_container(_Deps(conductor=conductor, **mocks))
    handler = _handler("on_doctor_cancel")
    cb = _cb()
    async with container() as request:
        await handler(
            cb, state=state, callback_answer=MagicMock(), dishka_container=request
        )
        await _wait(lambda: mocks["proposals"].set_fate.await_count > 0)
    assert cb.bot.delete_messages.await_args.args == (_GROUP, [601, 610, 701, 702])
    await conductor.shutdown()
