"""The doctor's topic talks — the doctor-side `brain_dialog` adapter (ф5 §4.4;
f7 observer §4.5).

A text line in a girl's personal topic enters the dialog: the message IS the
entry, there is no screen to open. Handlers are ENQUEUE-ONLY (§4.18-A6): resolve
the case, retire live keyboards (A4 — new input kills a stale ✅), submit the line
to the per-topic conductor. The batch runner (`runner.py`) composes prompts and
drives the engine; FSM state is topic-shared (CHAT_TOPIC, D1), so many writers
drive ONE dialog. The ✅ press is commit-what-is-on-screen (f7 locked rule 5):
resolve the pending proposal ROW, gate decision kinds by the rights matrix, run
the press body under the topic lock via `run_exclusive` — a racing line waits,
never voids; the observer supersedes later.
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.exceptions import (
    TelegramBadRequest,
)
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.doctor.features.board.render import force_ru
from apps.doctor.features.dialog.media import (
    DoctorMediaSeam,
    _retire_live_keyboards,
    handle_media,
)
from apps.doctor.features.dialog.runner import _deps, _speakers_of, _tool_context
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict
from apps.doctor.services.decision_rights import DecisionKind
from apps.doctor.services.dialog_service import DoctorDialogService, TopicCase
from apps.doctor.services.relay_executor import RelayExecutor
from libs.core.timezone import now_tashkent
from libs.doctor_link import DoctorVerdictKind
from libs.files.capture import FileCaptureService
from libs.flows.brain_dialog import BrainDialogSG, confirm_turn
from libs.flows.observer_proposals import (
    DesignatedPresser,
    ObserverProposalKind,
    ProposalFate,
    ProposalPressSide,
    ProposalRow,
    collect_dialog_screen_ids,
    resolve_pending_row,
    write_confirmed_fate,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.llm.capture.model import DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.llm.mcp.registry import ToolSignals
from libs.models.enums import Surface
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.direct_address import is_direct_address
from libs.telegram.media_albums import FilePair
from libs.templates.flows import FlowPrompts
from libs.templates.observer import ObserverTemplates
from libs.templates.topic_group import TopicGroupTemplates
from libs.vision.transcribe import (
    AudioTranscriber,
)

logger = structlog.get_logger(__name__)

# Only DECISION kinds are matrix-gated on ✅ (Clarify 6): a relay preview is the
# doctor's own outbound text, not a medical decision; a clarify raise has no ✅.
_DECISION_KINDS: dict[ObserverProposalKind, DecisionKind] = {
    ObserverProposalKind.VERDICT: DecisionKind.VERDICT,
    ObserverProposalKind.REPEAT_ENTRY: DecisionKind.REPEAT_ENTRY,
    ObserverProposalKind.PROGRAM_SWITCH: DecisionKind.PROGRAM_SWITCH,
    ObserverProposalKind.PRE_ENTRY: DecisionKind.PRE_ENTRY,
}


async def _commit_question_ruling(
    signals: ToolSignals, board: DoctorBoardService, *, case_id: int
) -> None:
    """f9 §4.6 steps 3-4: a ruling that ANSWERS a pre-entry question repaints her
    question surfaces ❓→🟢/🔴 and releases the sweep hold. A repeat-entry ruling
    rides the same cascade when it closed a question; a program switch never
    does."""
    answers_question = signals.decision_kind == DecisionKind.PRE_ENTRY.value or (
        signals.decision_kind == DecisionKind.REPEAT_ENTRY.value
        and signals.question_event_id is not None
    )
    if answers_question:
        await board.commit_question_ruling_surface(
            case_id=case_id, allow=signals.decision_answer != "no"
        )


def _make_outcome_ok(
    tool_context: Any,
) -> Callable[[], Awaitable[bool]]:
    """The C7 DB-outcome seatbelt: a committed verdict OR decision signal is the
    truth — the brain's words never are (Clarify 4)."""

    async def outcome_ok() -> bool:
        signals = tool_context.signals
        return signals.verdict_committed or bool(
            getattr(signals, "decision_committed", False)
        )

    return outcome_ok


def create_doctor_dialog_router() -> Router:
    """Build the doctor topic-dialog router (name='doctor_dialog')."""
    router = Router(name="doctor_dialog")

    @router.message(F.text, StateFilter(None, BrainDialogSG))
    @inject
    async def on_doctor_dialog_text(
        msg: Message,
        state: FSMContext,
        dialog: FromDishka[DoctorDialogService],
        conductor: FromDishka[TopicTurnConductor],
    ) -> None:
        # Enqueue-only (§4.18-A6): the widened StateFilter (None + ALL brain
        # states) means a line arriving during `normalizing` queues instead of
        # falling through to the media catch-all (the §1 silent-drop, now dead).
        assert msg.from_user is not None
        assert msg.bot is not None
        topic = await dialog.case_for_topic(
            chat_id=msg.chat.id, thread_id=msg.message_thread_id
        )
        if topic is None:
            # The General thread (C26) or plain chatter in a dead topic.
            return
        force_ru()
        await _retire_live_keyboards(msg, state)
        line = TopicLine(
            message_id=msg.message_id,
            from_id=msg.from_user.id,
            text=msg.text or "",
            surface=Surface.DOCTOR_OPERATOR.value,
            ts=now_tashkent().isoformat(),
            reply_to_message_id=(
                msg.reply_to_message.message_id
                if msg.reply_to_message is not None
                else None
            ),
            reply_quote=(
                msg.reply_to_message.text
                if msg.reply_to_message is not None and msg.reply_to_message.text
                else None
            ),
        )
        await conductor.submit(
            TopicKey(chat_id=msg.chat.id, thread_id=msg.message_thread_id),
            line,
            urgent=await is_direct_address(msg),
        )

    @router.message()
    @inject
    async def on_doctor_dialog_media(
        msg: Message,
        state: FSMContext,
        dishka_container: AsyncContainer,
    ) -> None:
        # The media seam's four deps are all APP-scoped singletons — resolve
        # them into ONE bundle so the fire-and-forget capture/transcribe tasks
        # outlive this request safely.
        seam = DoctorMediaSeam(
            dialog=await dishka_container.get(DoctorDialogService),
            conductor=await dishka_container.get(TopicTurnConductor),
            transcriber=await dishka_container.get(AudioTranscriber),
            capture=await dishka_container.get(FileCaptureService),
        )
        await handle_media(msg, state, seam)

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_doctor_confirm(  # noqa: PLR0913 — 5 DI deps (handlers.md cap) + press ctx
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        dishka_container: AsyncContainer,
        dialog: FromDishka[DoctorDialogService],
        board: FromDishka[DoctorBoardService],
        manager: FromDishka[DoctorOperatorProcessManager],
        conductor: FromDishka[TopicTurnConductor],
        proposals: FromDishka[ProposalPressSide],
    ) -> None:
        await _run_doctor_confirm(
            cb,
            state,
            callback_answer,
            dishka_container,
            dialog,
            board,
            manager,
            conductor,
            proposals,
        )

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_doctor_edit(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        dialog: FromDishka[DoctorDialogService],
        proposals: FromDishka[ProposalPressSide],
    ) -> None:
        await _run_doctor_edit(cb, state, callback_answer, dialog, proposals)

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_doctor_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        dialog: FromDishka[DoctorDialogService],
        manager: FromDishka[DoctorOperatorProcessManager],
        proposals: FromDishka[ProposalPressSide],
        conductor: FromDishka[TopicTurnConductor],
    ) -> None:
        await _run_doctor_cancel(
            cb, state, callback_answer, dialog, manager, proposals, conductor
        )

    return router


async def _run_doctor_edit(
    cb: CallbackQuery,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    dialog: DoctorDialogService,
    proposals: ProposalPressSide,
) -> None:
    """✏️ under the SAME rights gate as ✅ (f8a §4.1 — the gate, not the topic
    lock: ✏️ mutates nothing, so it needs no serialization): a wrong presser is
    refused with a toast; a legal presser's ✏️ stays a silent no-op (the typed
    correction remains the edit, A4 unchanged; the middleware auto-answers)."""
    force_ru()
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    assert cb.from_user is not None
    topic = await dialog.case_for_topic(
        chat_id=cb.message.chat.id, thread_id=cb.message.message_thread_id
    )
    if topic is None:
        return  # topic gone mid-dialog: ungated silent no-op (as today)
    data = await state.get_data()
    await _press_gate(
        cb,
        callback_answer,
        dialog=dialog,
        proposals=proposals,
        topic=topic,
        data=data,
        presser_id=cb.from_user.id,
    )


async def _run_doctor_cancel(
    cb: CallbackQuery,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    dialog: DoctorDialogService,
    manager: DoctorOperatorProcessManager,
    proposals: ProposalPressSide,
    conductor: TopicTurnConductor,
) -> None:
    """◀ — the SAME rights gate as ✅ (f8a §4.1), then delete-at-press (owner
    revision 2026-07-18): the dialog messages leave the group immediately; the
    fate write runs under the topic lock (`run_exclusive`), so a ◀ racing an
    in-flight ✅ body waits for it and finds the row already resolved instead of
    cancelling a committed decision (post-work reviewer blocker)."""
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    assert cb.from_user is not None
    bot = cb.bot  # narrowed once — the closure below captures it
    presser_id = cb.from_user.id
    chat_id = cb.message.chat.id
    data = await state.get_data()
    case_id = int(data.get("case_id") or 0)
    topic = await dialog.case_for_topic(
        chat_id=chat_id, thread_id=cb.message.message_thread_id
    )
    if topic is not None:
        gate = await _press_gate(
            cb,
            callback_answer,
            dialog=dialog,
            proposals=proposals,
            topic=topic,
            data=data,
            presser_id=presser_id,
        )
        if gate is None:
            return  # refused / stale / outdated — nothing cancelled
        row: ProposalRow | None = gate[0]
    else:
        # topic gone mid-dialog: proceed UNGATED exactly as today.
        row = await resolve_pending_row(
            proposals,
            data,
            chat_id=chat_id,
            thread_id=cb.message.message_thread_id,
        )
    # Delete-at-press (owner revision): every bot dialog message goes NOW,
    # including the topic's tracked evidence-album ids (f8b §4.9).
    album_ids = await proposals.album_ids_for_topic(
        chat_id, cb.message.message_thread_id
    )
    await _delete_dialog_screen(
        bot,
        chat_id,
        data,
        pressed_msg_id=cb.message.message_id,
        proposal_msg_id=row.proposal_msg_id if row is not None else None,
        album_ids=album_ids,
    )
    key = TopicKey(chat_id=chat_id, thread_id=cb.message.message_thread_id)
    flow_run_id = str(data.get("flow_run_id", ""))

    async def _cancel_body() -> None:
        if row is not None:
            fresh = await proposals.get(row.id)
            if fresh is not None and fresh.fate is not None:
                # A racing ✅ body committed first (the sub-second double-tap
                # window) and already closed the dialog — nothing to cancel.
                logger.info(
                    "observer_press_already_resolved",
                    manager_id=presser_id,
                    case_id=case_id,
                    pid=row.id,
                )
                return
            if fresh is not None:
                await proposals.set_fate(
                    fresh.id, ProposalFate.CANCELLED, actor_id=presser_id
                )
                logger.info(
                    "observer_proposal_cancelled",
                    pid=fresh.id,
                    kind=fresh.kind.value,
                    manager_id=presser_id,
                )
        await state.clear()
        await leave_claude_surface(
            case_id,
            (manager,),
            operator_id=int(data.get("initiator_id") or presser_id),
        )
        logger.info(
            "doctor_dialog_cancelled",
            case_id=case_id,
            flow_run_id=flow_run_id,
        )

    conductor.run_exclusive(key, _cancel_body)


def _required_presser(row: ProposalRow) -> DesignatedPresser | None:
    """The finger a proposal's buttons wait for, from its stamped columns (f8a
    §4.1). NULL columns → None (a legacy row / clarify — the caller decides the
    fallback: a decision falls back to the case duty doctor, a relay stays open)."""
    if row.designated_presser_id is None:
        return None
    return DesignatedPresser(
        telegram_id=row.designated_presser_id,
        role=row.designated_presser_role or "doctor",
        name=row.designated_presser_name or "",
    )


async def _press_gate(
    cb: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    dialog: DoctorDialogService,
    proposals: ProposalPressSide,
    topic: TopicCase,
    data: dict[str, Any],
    presser_id: int,
) -> tuple[ProposalRow, DesignatedPresser | None, DecisionKind | None] | None:
    """f8a §4.1 press gate for ✅/✏️/◀. Resolve the pressed proposal by its OWN
    message id FIRST (side-by-side pending kinds are legal — Amendment 1); an
    outdated press (a DIFFERENT proposal is pending) strips the pressed keyboard
    + toasts «⬇️ Устарело …»; nothing pending is a silent stale strip. Then the
    FINGER gate: the designated presser must match — a wrong CLINIC member gets
    the NAMED toast, anyone else the no-access toast, either way a wrong-role
    bump; the keyboard survives. Returns (row, required_presser, decision_kind)
    or None when nothing may run."""
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)
    chat_id = cb.message.chat.id
    thread_id = cb.message.message_thread_id
    pressed_msg_id = cb.message.message_id
    row = await proposals.pending_by_msg_id(chat_id, thread_id, pressed_msg_id)
    if row is None:
        fallback = await resolve_pending_row(
            proposals, data, chat_id=chat_id, thread_id=thread_id
        )
        with contextlib.suppress(TelegramBadRequest):
            await cb.bot.edit_message_reply_markup(
                chat_id=chat_id, message_id=pressed_msg_id, reply_markup=None
            )
        if fallback is not None:
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=ObserverTemplates.outdated_toast())
            callback_answer.disable()
            logger.info(
                "observer_outdated_press",
                case_id=topic.case.id,
                manager_id=presser_id,
                pid=fallback.id,
                pressed_msg_id=pressed_msg_id,
            )
        else:
            logger.info(
                "observer_confirm_stale_row",
                case_id=topic.case.id,
                manager_id=presser_id,
                chat_id=chat_id,
                thread_id=thread_id,
            )
        return None
    decision_kind = _DECISION_KINDS.get(row.kind)
    required = _required_presser(row)
    if required is None and decision_kind is not None:
        # A legacy decision row (NULL columns) falls back to the case duty doctor.
        required = await dialog.designated_presser_for(topic)
        if required is None:
            # Post-work reviewer blocker: a decision with NO resolvable presser
            # (registry mis-seed / roster rotation) must fail CLOSED, never fall
            # through to an ungated commit. Mirrors `_relay_presser`'s refuse.
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=TopicGroupTemplates.no_access())
            callback_answer.disable()
            logger.error(
                "observer_press_refused_no_designated_presser",
                case_id=topic.case.id,
                manager_id=presser_id,
                pid=row.id,
                kind=row.kind.value,
            )
            return None
    if required is not None and required.telegram_id != presser_id:
        await proposals.bump_wrong_role(row.id)
        if await dialog.is_clinic_member(topic, telegram_id=presser_id):
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=ObserverTemplates.press_owner_toast(required.name))
            logger.info(
                "observer_press_owner_refused",
                case_id=topic.case.id,
                manager_id=presser_id,
                pid=row.id,
                kind=row.kind.value,
                required_id=required.telegram_id,
            )
        else:
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=TopicGroupTemplates.no_access())
            logger.info(
                "observer_confirm_refused_no_rights",
                case_id=topic.case.id,
                manager_id=presser_id,
                kind=row.kind.value,
                pid=row.id,
            )
        callback_answer.disable()
        return None
    return row, required, decision_kind


async def _write_decision_fate(
    proposals: ProposalPressSide,
    row: ProposalRow,
    *,
    actor_role: str | None,
    presser_id: int,
    effect_id: int | None,
) -> None:
    """Clarify 14: committed == chain head → confirmed; differing →
    edited_confirmed with the {first, final} diff (shared helper — post-work
    dedup)."""
    edited = await write_confirmed_fate(
        proposals,
        row,
        presser_id=presser_id,
        actor_role=actor_role,
        effect_event_id=effect_id,
    )
    logger.info(
        "observer_proposal_confirmed",
        pid=row.id,
        kind=row.kind.value,
        edited=edited,
        manager_id=presser_id,
    )


async def _resolve_evidence_pairs(
    dialog: DoctorDialogService, topic: TopicCase, facts_raw: object
) -> list[FilePair]:
    """The confirm's `evidence_file_nos` → (file_id, kind) pairs (f8b §4.9).
    A missing / malformed facts stash yields no album — the record still posts."""
    if not isinstance(facts_raw, str) or not facts_raw:
        return []
    try:
        facts = json.loads(facts_raw)
    except (ValueError, TypeError):
        # An unparsable stash is an upstream brain/stash bug — leave a trace
        # (post-work reviewer finding: otherwise "no evidence cited" and
        # "citation corrupted" are indistinguishable after the fact).
        logger.warning("confirm_facts_unparsable", case_id=topic.case.id)
        return []
    if not isinstance(facts, dict):
        logger.warning("confirm_facts_unparsable", case_id=topic.case.id)
        return []
    nos = [n for n in facts.get("evidence_file_nos", []) if isinstance(n, int)]
    if not nos:
        return []
    return await dialog.evidence_pairs(topic, nos)


async def _delete_dialog_screen(
    bot: Bot,
    chat_id: int,
    data: dict[str, Any],
    *,
    pressed_msg_id: int,
    proposal_msg_id: int | None,
    album_ids: Sequence[int] = (),
) -> int:
    """Owner revision 2026-07-18 (delete-at-press): every bot dialog message —
    the pressed confirm, the drafts, a relay's tool-posted proposal, and its
    evidence album (f8b §4.9) — leaves the group the moment a press passes the
    gate. Returns how many were deleted."""
    ids = collect_dialog_screen_ids(
        data,
        pressed_msg_id=pressed_msg_id,
        proposal_msg_id=proposal_msg_id,
        album_ids=album_ids,
    )
    await delete_messages_chunked(bot, chat_id, ids)
    return len(ids)


async def _pending_or_drop(
    proposals: ProposalPressSide,
    row_id: int,
    *,
    presser_id: int,
    log_extra: dict[str, Any],
) -> ProposalRow | None:
    """Post-work CR: re-resolve UNDER the topic lock — two presses can both
    pass the gate before either body runs (run_exclusive only serializes the
    bodies), and the first body is what writes the fate. None = already
    resolved; the caller drops instead of re-sending / re-committing."""
    fresh = await proposals.get(row_id)
    if fresh is None or fresh.fate is not None:
        logger.info(
            "observer_press_already_resolved",
            manager_id=presser_id,
            **log_extra,
        )
        return None
    return fresh


async def _execute_relay(
    dishka_container: AsyncContainer,
    *,
    row: ProposalRow,
    presser_id: int,
    topic: TopicCase,
    proposals: ProposalPressSide,
    log_extra: dict[str, Any],
) -> None:
    """Task 8: the deterministic send from the row payload (fork B-ii).
    Resolved from the REQUEST container — a 6th FromDishka would break the
    handlers.md §2 cap; the press seam already carries it. Owner revision
    2026-07-18: the proposal screen is already deleted at the press, so a
    failure here has NO group surface — page the error topic with the relay
    identity (the row + its payload persist in the DB for the manual replay)."""
    executor = await dishka_container.get(RelayExecutor)
    try:
        await executor.execute(row=row, presser_id=presser_id, topic=topic)
    except Exception:
        logger.exception(
            "observer_relay_execute_failed",
            manager_id=presser_id,
            **log_extra,
        )


async def _run_doctor_confirm(  # noqa: PLR0913 — the press seam bundle
    cb: CallbackQuery,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    dishka_container: AsyncContainer,
    dialog: DoctorDialogService,
    board: DoctorBoardService,
    manager: DoctorOperatorProcessManager,
    conductor: TopicTurnConductor,
    proposals: ProposalPressSide,
) -> None:
    """✅ — commit-what-is-on-screen (f7 §4.5 steps 1-6): resolve the ROW, gate
    decision kinds by the matrix, flash the toast, then run the press body
    under the topic lock (`run_exclusive` awaits an in-flight turn)."""
    assert cb.from_user is not None
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    bot = cb.bot  # narrowed once — the closures below capture it
    message = cb.message  # narrowed; the closures keep the narrowing
    presser_id = cb.from_user.id
    topic = await dialog.case_for_topic(
        chat_id=cb.message.chat.id, thread_id=cb.message.message_thread_id
    )
    if topic is None:
        # Case gone between dialog start and the press — rare race, never silent.
        logger.info(
            "doctor_confirm_dropped_no_case",
            chat_id=cb.message.chat.id,
            thread_id=cb.message.message_thread_id,
            manager_id=cb.from_user.id,
        )
        return
    case = topic.case
    thread_id = cb.message.message_thread_id or 0
    force_ru()

    data = await state.get_data()

    # Steps 1-2 of §4.5: resolve the pending row + gate decision kinds.
    gate = await _press_gate(
        cb,
        callback_answer,
        dialog=dialog,
        proposals=proposals,
        topic=topic,
        data=data,
        presser_id=presser_id,
    )
    if gate is None:
        return
    row, required, _decision_kind = gate

    flow_run_id = str(data.get("flow_run_id", ""))
    log_extra: dict[str, Any] = {
        "flow_run_id": flow_run_id,
        "case_id": case.id,
        "contact_id": case.contact_id,
        "pid": row.id,
    }
    key = TopicKey(chat_id=cb.message.chat.id, thread_id=cb.message.message_thread_id)

    # 3. Flash the toast, then DELETE-AT-PRESS (owner revision 2026-07-18):
    # every bot dialog message — pressed confirm, drafts, a relay's tool-posted
    # proposal — leaves the group NOW. The recording runs in the background and
    # the presser never learns about it; a background failure pages the error
    # topic and is repaired by a manual owner operation.
    await _flash_toast(cb, callback_answer, data)
    album_ids = await proposals.album_ids_for_topic(
        message.chat.id, message.message_thread_id
    )
    deleted = await _delete_dialog_screen(
        bot,
        message.chat.id,
        data,
        pressed_msg_id=message.message_id,
        proposal_msg_id=row.proposal_msg_id,
        album_ids=album_ids,
    )
    logger.info(
        "observer_confirmation_deleted",
        kind=row.kind.value,
        count=deleted,
        **log_extra,
    )

    tool_context = _tool_context(
        bot=cb.bot,
        container=dishka_container,
        telegram_id=cb.from_user.id,
        contact_id=case.contact_id,
        case_id=case.id,
        confirmed=True,  # ONLY the ✅ turn unlocks the record tools
        speakers=_speakers_of(data.get("speaker_map", {})),
        # f9 §4.6-2: the ruling's group_key — a press retry dedups on it.
        proposal_id=row.id,
    )

    outcome_ok = _make_outcome_ok(tool_context)

    async def _on_success() -> None:
        await _write_decision_fate(
            proposals,
            row,
            actor_role=required.role if required is not None else None,
            presser_id=presser_id,
            effect_id=getattr(tool_context.signals, "decision_event_id", None),
        )
        fresh = await state.get_data()
        signals = tool_context.signals
        if signals.verdict_committed:
            # `record_response` sets the kind in the same breath as
            # `verdict_committed` — constructing the enum FAILS LOUD if the two
            # signals ever drift (a rejected girl once rendered as accepted).
            kind = DoctorVerdictKind(signals.verdict_kind or "")
            # f8b §4.9: the verdict record keeps its evidence album — resolve the
            # confirm's `evidence_file_nos` to (file_id, kind) pairs.
            evidence = await _resolve_evidence_pairs(
                dialog, topic, fresh.get("confirm_facts")
            )
            # Owner revision 2026-07-18: the pressed confirm was deleted AT the
            # press, so the verdict record is always POSTED FRESH + pinned.
            await board.commit_verdict_surface(
                case_id=case.id,
                thread_id=thread_id,
                verdict=RecordedVerdict(
                    text=str(fresh.get("confirm_body") or ""),
                    kind=kind,
                    has_treatment=signals.verdict_has_treatment,
                    has_analyses=signals.verdict_has_analyses,
                ),
                actor_id=cb.from_user.id,
                evidence=evidence,
            )
        await _commit_question_ruling(signals, board, case_id=case.id)
        # A program-switch decision needs no surface work: the confirmation was
        # deleted at the press; the recolor + card + journal are the record (R3).
        await state.clear()
        await leave_claude_surface(
            case.id,
            (manager,),
            operator_id=int(fresh.get("initiator_id") or cb.from_user.id),
            capture_outcome=DialogOutcome.CONFIRMED,
        )
        logger.info("doctor_dialog_confirmed", **log_extra)
        logger.info("doctor_dialog_completed", **log_extra)

    # 4-5. The press body runs OFF-handler under the topic lock: run_exclusive
    # AWAITS an in-flight turn (locked rule 5 — no queue pre-checks, no stale
    # re-queue). Branch by row kind: a relay is a deterministic send from the
    # row payload; a decision keeps the f5 confirm_turn invariant chain.
    async def _confirm_body() -> None:
        fresh_row = await _pending_or_drop(
            proposals, row.id, presser_id=presser_id, log_extra=log_extra
        )
        if fresh_row is None:
            return
        if row.kind is ObserverProposalKind.RELAY_OUT:
            await _execute_relay(
                dishka_container,
                row=fresh_row,
                presser_id=presser_id,
                topic=topic,
                proposals=proposals,
                log_extra=log_extra,
            )
            return
        await confirm_turn(
            _deps(
                topic,
                bot=bot,
                manager=manager,
                state=state,
                thread_id=thread_id,
                flow_run_id=flow_run_id,
                initiator_id=int(data.get("initiator_id") or cb.from_user.id),
                # group_sender deliberately omitted (fix-1 T5): this handler is
                # AT the handlers.md §2 five-dep cap and its container.get count
                # is at its shrink-only pin, so neither wiring route is open
                # here. The press path runs silent_failure=True, so its only
                # group send is the rare «saved but the screen is stale»
                # fallback — unchanged from today. Residual noted for fix-4.
            ),
            tool_context=tool_context,
            outcome_ok=outcome_ok,
            on_success=_on_success,
            log_extra=log_extra,
            silent_failure=True,
            on_failure=_close_dialog_after_failure,
        )

    async def _close_dialog_after_failure(_category: str | None) -> None:
        # Owner revision 2026-07-18: the screen is already gone (delete-at-
        # press), so a failed recording cannot be retried from the group. Close
        # the dialog; `confirm_turn` already paged the error topic, the pending
        # row stays in the DB for the manual owner operation.
        await state.clear()
        await leave_claude_surface(
            case.id,
            (manager,),
            operator_id=int(data.get("initiator_id") or cb.from_user.id),
        )

    conductor.run_exclusive(key, _confirm_body)


async def _flash_toast(
    cb: CallbackQuery,
    callback_answer: CallbackAnswer,
    data: dict[str, Any],
) -> None:
    """The ✅ toast fires NOW — the brain pre-composed it on the confirm turn;
    the outcome arrives a model-turn later, past Telegram's answer window. The
    press deletes the whole dialog right after this toast (owner revision
    2026-07-18) — the toast is the only acknowledgment the presser sees."""
    toast = str(data.get("confirm_toast") or "") or FlowPrompts.brain_doing()
    with contextlib.suppress(TelegramBadRequest):
        await cb.answer(text=toast)
    callback_answer.disable()
