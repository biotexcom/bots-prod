"""The doctor's topic talks — the doctor-side `brain_dialog` adapter (ф5 §4.4).

A text line in a girl's personal topic enters the dialog: the message IS the
entry, there is no screen to open. Handlers are ENQUEUE-ONLY (§4.18-A6): resolve
the case, retire live keyboards (A4 — new input kills a stale ✅), submit the line
to the per-topic conductor. The batch runner (`runner.py`) composes prompts and
drives the engine; FSM state is topic-shared (CHAT_TOPIC, D1), so many writers
drive ONE dialog. The confirm/edit/cancel callbacks still run in-handler here.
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
from apps.doctor.features.dialog.templates import DoctorDialogTemplates
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict
from apps.doctor.services.dialog_service import DoctorDialogService
from libs.core.timezone import now_tashkent
from libs.doctor_link import DoctorVerdictKind
from libs.flows.brain_dialog import BrainDialogSG, confirm_turn
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import (
    SYNTHETIC_CONFIRM_PRESS,
    TopicKey,
    TopicLine,
    TopicTurnConductor,
)
from libs.llm.capture.model import DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.models.enums import Surface
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.direct_address import is_direct_address
from libs.templates.flows import FlowPrompts
from libs.templates.topic_group import TopicGroupTemplates

logger = structlog.get_logger(__name__)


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
        # No media route into a doctor topic until ф7 — never crash, never reply.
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
    async def on_doctor_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        dishka_container: AsyncContainer,
        dialog: FromDishka[DoctorDialogService],
        board: FromDishka[DoctorBoardService],
        manager: FromDishka[DoctorOperatorProcessManager],
        conductor: FromDishka[TopicTurnConductor],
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
        )

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def on_doctor_edit(cb: CallbackQuery) -> None:
        # Buttonless composer: a typed correction IS the edit.
        force_ru()
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=DoctorDialogTemplates.edit_hint())

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_doctor_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        manager: FromDishka[DoctorOperatorProcessManager],
    ) -> None:
        assert cb.bot is not None
        assert cb.message is not None
        assert cb.from_user is not None
        data = await state.get_data()
        case_id = int(data.get("case_id") or 0)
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


async def _run_doctor_confirm(  # noqa: PLR0915
    cb: CallbackQuery,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    dishka_container: AsyncContainer,
    dialog: DoctorDialogService,
    board: DoctorBoardService,
    manager: DoctorOperatorProcessManager,
    conductor: TopicTurnConductor,
) -> None:
    """✅ on the confirm screen — the D5 double lock (rights-gated press) then the
    CONFIRMED turn OFF-handler under the topic lock (§4.18)."""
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

    # D5 press gate (owner 2026-07-14 — «кнопку может нажать только врач»): only a
    # rights holder's ✅ reaches the model turn. Anyone else → a self-dismissing
    # no-access toast, nothing runs (middleware.md §5). The double lock: this
    # gates the FINGER; the cited-author check (B1) gates the WORDS.
    actor = await dialog.verdict_actor_for(topic, telegram_id=cb.from_user.id)
    if actor is None:
        logger.info(
            "doctor_confirm_refused_no_rights",
            case_id=case.id,
            manager_id=cb.from_user.id,
        )
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=TopicGroupTemplates.no_access())
        callback_answer.disable()
        return

    data = await state.get_data()
    flow_run_id = str(data.get("flow_run_id", ""))
    log_extra: dict[str, Any] = {
        "flow_run_id": flow_run_id,
        "case_id": case.id,
        "contact_id": case.contact_id,
    }
    key = TopicKey(chat_id=cb.message.chat.id, thread_id=cb.message.message_thread_id)

    async def _confirm_stale() -> None:
        # ф6 T15 (§4.13): the ✅ arrived after new lines — never a ghost commit.
        # Honest toast, pull the pressed keyboard, and re-queue the press as an
        # INPUT line so the person's intent survives; the runner folds the newer
        # lines in and RE-PRESENTS a fresh confirm.
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=DoctorDialogTemplates.confirm_stale())
        callback_answer.disable()
        with contextlib.suppress(TelegramBadRequest):
            await bot.edit_message_reply_markup(
                chat_id=message.chat.id,
                message_id=message.message_id,
                reply_markup=None,
            )
        await conductor.submit(
            key,
            TopicLine(
                message_id=message.message_id,
                from_id=presser_id,
                text=SYNTHETIC_CONFIRM_PRESS,
                surface=Surface.DOCTOR_OPERATOR.value,
                ts=now_tashkent().isoformat(),
            ),
        )
        logger.info("topic_confirm_skipped_stale", **log_extra)
        logger.info("synthetic_confirm_line_enqueued", **log_extra)

    # Pre-check FIRST, before any toast (§4.13): only a clean press (lock free +
    # empty queue) runs the optimistic-toast path.
    if not await conductor.try_begin_exclusive(key):
        await _confirm_stale()
        return

    await _flash_toast(cb, callback_answer, data)

    tool_context = _tool_context(
        bot=cb.bot,
        container=dishka_container,
        telegram_id=cb.from_user.id,
        contact_id=case.contact_id,
        case_id=case.id,
        confirmed=True,  # ONLY the ✅ turn unlocks record_response
        speakers=_speakers_of(data.get("speaker_map", {})),
    )

    async def outcome_ok() -> bool:
        # The tool sets this strictly AFTER the candidate event was written —
        # the brain's words are never the truth (Clarify 4).
        return tool_context.signals.verdict_committed

    async def _on_success() -> None:
        fresh = await state.get_data()
        signals = tool_context.signals
        # `record_response` sets the kind in the same breath as
        # `verdict_committed`, which is what gated us here — so it is present.
        # Constructing the enum (rather than passing the raw string on) makes
        # that FAIL LOUD if the two signals ever drift apart: an unrecognized
        # kind used to render as «Подходит», i.e. a rejected girl shown as
        # accepted. A loud error lands in the error topic and the next rebuild
        # re-posts the verdict; a silent green does neither.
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
        await state.clear()
        await leave_claude_surface(
            case.id,
            (manager,),
            operator_id=int(fresh.get("initiator_id") or cb.from_user.id),
            capture_outcome=DialogOutcome.CONFIRMED,
        )
        logger.info("doctor_dialog_confirmed", **log_extra)
        logger.info("doctor_dialog_completed", **log_extra)

    # The model turn runs OFF-handler under the topic lock (§4.18): the webhook
    # returns at once (never holds the isolation lock across a model turn). The
    # internal queue.size check is the TOCTOU belt for a line landing between the
    # pre-check and this submit — it then skips stale like the exit below.
    async def _confirm_body() -> None:
        if await conductor.queue.size(key) > 0:
            logger.info("topic_confirm_skipped_stale", case_id=case.id)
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

    if not conductor.submit_exclusive(key, _confirm_body):
        await _confirm_stale()


async def _flash_toast(
    cb: CallbackQuery, callback_answer: CallbackAnswer, data: dict[str, Any]
) -> None:
    """The ✅ toast fires NOW — the brain pre-composed it on the confirm turn; the
    outcome arrives a model-turn later, past Telegram's answer window. The pressed
    keyboard dies with it so a dead ✅ cannot invite a second press."""
    toast = str(data.get("confirm_toast") or "") or FlowPrompts.brain_doing()
    with contextlib.suppress(TelegramBadRequest):
        await cb.answer(text=toast)
    callback_answer.disable()
    if cb.bot is not None and cb.message is not None:
        with contextlib.suppress(TelegramBadRequest):
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.message.chat.id,
                message_id=cb.message.message_id,
                reply_markup=None,
            )
