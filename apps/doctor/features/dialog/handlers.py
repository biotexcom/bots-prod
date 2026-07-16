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
from typing import Any

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.doctor.features.board.render import force_ru
from apps.doctor.features.dialog.runner import _deps, _speakers_of, _tool_context
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict
from apps.doctor.services.decision_rights import DecisionKind
from apps.doctor.services.dialog_service import DoctorDialogService, TopicCase
from libs.core.timezone import now_tashkent
from libs.doctor_link import DoctorVerdictKind
from libs.flows.brain_dialog import BrainDialogSG, confirm_turn
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ObserverProposalsRepo,
    ProposalFate,
    ProposalRow,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.llm.capture.model import DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.models.enums import Surface
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.direct_address import is_direct_address
from libs.templates.flows import FlowPrompts
from libs.templates.topic_group import TopicGroupTemplates

logger = structlog.get_logger(__name__)

# Only DECISION kinds are matrix-gated on ✅ (Clarify 6): a relay preview is the
# doctor's own outbound text, not a medical decision; a clarify raise has no ✅.
_DECISION_KINDS: dict[ObserverProposalKind, DecisionKind] = {
    ObserverProposalKind.VERDICT: DecisionKind.VERDICT,
    ObserverProposalKind.REPEAT_ENTRY: DecisionKind.REPEAT_ENTRY,
    ObserverProposalKind.PROGRAM_SWITCH: DecisionKind.PROGRAM_SWITCH,
}


async def _retire_live_keyboards(msg: Message, state: FSMContext) -> None:
    """A4: new input retires every earlier keyboard the moment it lands —
    pressing a stale ✅ later would confirm a stale intent. 400s suppressed
    (already-stripped / user messages in the ledger)."""
    assert msg.bot is not None
    data = await state.get_data()
    # Transient-complete per error-handling.md §5: a Telegram blip while
    # stripping an OLD keyboard must never abort ingesting the NEW line.
    for mid in data.get("dialog_msg_ids", []):
        with contextlib.suppress(
            TelegramBadRequest, TelegramNetworkError, TelegramServerError
        ):
            await msg.bot.edit_message_reply_markup(
                chat_id=msg.chat.id, message_id=int(mid), reply_markup=None
            )


async def _execute_relay(
    *, row: ProposalRow, presser_id: int, topic: TopicCase
) -> bool:
    """The RELAY_OUT press seam — Task 8 replaces this body with the real
    `RelayExecutor`. Until then a confirmed relay press logs LOUD (error topic)
    and keeps the buttons (G7 retry); the probe suite, not prod, is the only
    live caller before Task 8."""
    logger.error(
        "observer_relay_executor_missing",
        pid=row.id,
        kind=row.kind.value,
        case_id=topic.case.id,
        manager_id=presser_id,
    )
    return False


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
    async def on_doctor_dialog_media(msg: Message) -> None:
        # No media route into a doctor topic until Task 11 — never crash.
        logger.info(
            "doctor_dialog_media_ignored",
            chat_id=msg.chat.id,
            thread_id=msg.message_thread_id,
            content_type=msg.content_type,
        )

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
        proposals: FromDishka[ObserverProposalsRepo],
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
    async def on_doctor_edit(cb: CallbackQuery) -> None:
        # ✏️ toast REMOVED (f7 locked rule 11): the middleware auto-answers
        # silently; a typed correction remains the edit (A4 unchanged).
        force_ru()

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_doctor_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        manager: FromDishka[DoctorOperatorProcessManager],
        proposals: FromDishka[ObserverProposalsRepo],
    ) -> None:
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
        assert cb.from_user is not None
        data = await state.get_data()
        case_id = int(data.get("case_id") or 0)
        row = await _resolve_row(
            proposals,
            data,
            chat_id=cb.message.chat.id,
            thread_id=cb.message.message_thread_id,
        )
        if row is not None:
            await proposals.set_fate(
                row.id, ProposalFate.CANCELLED, actor_id=cb.from_user.id
            )
        draft_ids = [int(i) for i in data.get("dialog_msg_ids", [])]
        await delete_messages_chunked(cb.bot, cb.message.chat.id, draft_ids)
        await state.clear()
        await leave_claude_surface(
            case_id,
            (manager,),
            operator_id=int(data.get("initiator_id") or cb.from_user.id),
        )
        logger.info(
            "doctor_dialog_cancelled",
            case_id=case_id,
            flow_run_id=str(data.get("flow_run_id", "")),
        )

    return router


async def _resolve_row(
    proposals: ObserverProposalsRepo,
    data: dict[str, Any],
    *,
    chat_id: int,
    thread_id: int | None,
) -> ProposalRow | None:
    """f7 §4.5 step 1: the FSM stash first, the topic's latest pending row as
    the fallback (a tool-raised proposal never stashes — Task 6). Returns None
    when nothing PENDING exists (stale keyboard)."""
    row: ProposalRow | None = None
    pid = data.get("pending_proposal_id")
    if pid:
        row = await proposals.get(int(pid))
    if row is None or row.fate is not None:
        row = await proposals.latest_pending(chat_id, thread_id)
    if row is None or row.fate is not None:
        return None
    return row


async def _press_gate(
    cb: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    dialog: DoctorDialogService,
    proposals: ObserverProposalsRepo,
    topic: TopicCase,
    data: dict[str, Any],
    presser_id: int,
) -> tuple[ProposalRow, Any, DecisionKind | None] | None:
    """§4.5 steps 1-2. Resolve the pending proposal row — missing/fated = a
    stale keyboard (superseded race): strip it, log, nothing commits. Then the
    rights gate for DECISION kinds only (Clarify 6; the matrix is per person
    per group, owner 2026-07-16) — refused → toast + counter. Returns
    (row, actor, decision_kind) or None when the press must not run."""
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)
    row = await _resolve_row(
        proposals,
        data,
        chat_id=cb.message.chat.id,
        thread_id=cb.message.message_thread_id,
    )
    if row is None:
        with contextlib.suppress(TelegramBadRequest):
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.message.chat.id,
                message_id=cb.message.message_id,
                reply_markup=None,
            )
        logger.info(
            "observer_confirm_stale_row",
            case_id=topic.case.id,
            manager_id=presser_id,
            chat_id=cb.message.chat.id,
            thread_id=cb.message.message_thread_id,
        )
        return None
    decision_kind = _DECISION_KINDS.get(row.kind)
    actor = None
    if decision_kind is not None:
        actor = await dialog.decision_actor_for(
            topic, kind=decision_kind, telegram_id=presser_id
        )
        if actor is None:
            logger.info(
                "observer_confirm_refused_no_rights",
                case_id=topic.case.id,
                manager_id=presser_id,
                kind=row.kind.value,
                pid=row.id,
            )
            await proposals.bump_wrong_role(row.id)
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=TopicGroupTemplates.no_access())
            callback_answer.disable()
            return None
    return row, actor, decision_kind


async def _run_doctor_confirm(  # noqa: PLR0913, PLR0915 — the press seam bundle
    cb: CallbackQuery,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    dishka_container: AsyncContainer,
    dialog: DoctorDialogService,
    board: DoctorBoardService,
    manager: DoctorOperatorProcessManager,
    conductor: TopicTurnConductor,
    proposals: ObserverProposalsRepo,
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
    row, actor, decision_kind = gate

    flow_run_id = str(data.get("flow_run_id", ""))
    log_extra: dict[str, Any] = {
        "flow_run_id": flow_run_id,
        "case_id": case.id,
        "contact_id": case.contact_id,
        "pid": row.id,
    }
    key = TopicKey(chat_id=cb.message.chat.id, thread_id=cb.message.message_thread_id)

    # 3. Flash the brain-precomposed toast. Strip-on-success (G7): decisions
    # strip with the flash (the confirm turn re-presents on failure); a relay
    # keeps its buttons until the send succeeds (Task 8 strips there).
    await _flash_toast(cb, callback_answer, data, strip=decision_kind is not None)

    tool_context = _tool_context(
        bot=cb.bot,
        container=dishka_container,
        telegram_id=cb.from_user.id,
        contact_id=case.contact_id,
        case_id=case.id,
        confirmed=True,  # ONLY the ✅ turn unlocks the record tools
        speakers=_speakers_of(data.get("speaker_map", {})),
    )

    async def outcome_ok() -> bool:
        # The tool sets its signal strictly AFTER the candidate event was
        # written — the brain's words are never the truth (Clarify 4).
        signals = tool_context.signals
        return signals.verdict_committed or bool(
            getattr(signals, "decision_committed", False)
        )

    async def _write_decision_fate() -> None:
        # Clarify 14: committed == chain head → confirmed; differing →
        # edited_confirmed with the {first, final} diff.
        first = await proposals.chain_first_payload(row.id)
        effect_id = getattr(tool_context.signals, "decision_event_id", None)
        role = actor.clinician_kind if actor is not None else None
        if first == row.payload:
            await proposals.set_fate(
                row.id,
                ProposalFate.CONFIRMED,
                actor_id=presser_id,
                actor_role=role,
                effect_event_id=effect_id,
            )
        else:
            await proposals.set_fate(
                row.id,
                ProposalFate.EDITED_CONFIRMED,
                actor_id=presser_id,
                actor_role=role,
                edit_diff={"first": first, "final": row.payload},
                effect_event_id=effect_id,
            )

    async def _on_success() -> None:
        await _write_decision_fate()
        fresh = await state.get_data()
        signals = tool_context.signals
        if signals.verdict_committed:
            # `record_response` sets the kind in the same breath as
            # `verdict_committed` — constructing the enum FAILS LOUD if the two
            # signals ever drift (a rejected girl once rendered as accepted).
            kind = DoctorVerdictKind(signals.verdict_kind or "")
            await board.commit_verdict_surface(
                case_id=case.id,
                thread_id=thread_id,
                verdict=RecordedVerdict(
                    text=str(fresh.get("confirm_body") or ""),
                    kind=kind,
                    has_treatment=signals.verdict_has_treatment,
                    has_analyses=signals.verdict_has_analyses,
                ),
                draft_ids=[int(i) for i in fresh.get("dialog_msg_ids", [])],
                actor_id=cb.from_user.id,
                bot=bot,
            )
        else:
            # A non-verdict decision (repeat-entry / program-switch, Task 7):
            # no pin chain — just the drafts cleanup.
            await delete_messages_chunked(
                bot,
                message.chat.id,
                [int(i) for i in fresh.get("dialog_msg_ids", [])],
            )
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
        if row.kind is ObserverProposalKind.RELAY_OUT:
            await _execute_relay(row=row, presser_id=presser_id, topic=topic)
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
            ),
            tool_context=tool_context,
            outcome_ok=outcome_ok,
            on_success=_on_success,
            log_extra=log_extra,
        )

    conductor.run_exclusive(key, _confirm_body)


async def _flash_toast(
    cb: CallbackQuery,
    callback_answer: CallbackAnswer,
    data: dict[str, Any],
    *,
    strip: bool,
) -> None:
    """The ✅ toast fires NOW — the brain pre-composed it on the confirm turn; the
    outcome arrives a model-turn later, past Telegram's answer window. `strip`
    pulls the pressed keyboard with the flash (decisions); a relay keeps its
    buttons until the send succeeds (G7 strip-on-success)."""
    toast = str(data.get("confirm_toast") or "") or FlowPrompts.brain_doing()
    with contextlib.suppress(TelegramBadRequest):
        await cb.answer(text=toast)
    callback_answer.disable()
    if strip and cb.bot is not None and cb.message is not None:
        with contextlib.suppress(TelegramBadRequest):
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.message.chat.id,
                message_id=cb.message.message_id,
                reply_markup=None,
            )
