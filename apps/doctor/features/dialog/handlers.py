"""The doctor's topic talks — the doctor-side `brain_dialog` adapter (ф5 §4.4).

A text line in a girl's personal topic enters the dialog: the message IS the
entry, there is no screen to open. `DoctorDialogService` composes the turn (the
case, the speaker, the first-turn picture); these handlers only drive the engine.

G1 (ACCEPTED for ф5, documented rather than "fixed"): the FSM key is
`(chat, user, thread)` — USER_IN_TOPIC. Two people writing in the same topic hold
two dialog states over ONE Claude session (`dialog_key=case_id`), and only the FSM
owner can press ✅ on the screen his own turn produced. In practice the
interrogation is 1:1; the per-topic re-key is ф5а's first work item. Do not
re-key here.
"""

from __future__ import annotations

import contextlib
from typing import Any
from uuid import uuid4

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.doctor.features.board.render import force_ru
from apps.doctor.features.dialog.templates import DoctorDialogTemplates
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict
from apps.doctor.services.dialog_service import (
    DoctorDialogService,
    DoctorTurn,
    TopicCase,
)
from libs.doctor_link import DoctorVerdictKind
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    confirm_turn,
    feed_input,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.capture.model import DialogMeta, DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import Surface
from libs.telegram.delete_messages import delete_messages_chunked
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)


def _deps(
    topic: TopicCase,
    *,
    bot: Bot,
    manager: DoctorOperatorProcessManager,
    state: FSMContext,
    thread_id: int,
    flow_run_id: str,
    initiator_id: int,
) -> BrainTurnDeps:
    """The engine seams for one doctor turn (RU output, dialog keyed by case)."""
    case = topic.case
    return BrainTurnDeps(
        bot=bot,
        manager=manager,
        state=state,
        target=DialogTarget(chat_id=topic.cfg.tg_group_id, thread_id=thread_id),
        dialog_key=case.id,
        output_language="ru",
        capture_meta=DialogMeta(
            surface=Surface.DOCTOR_OPERATOR,
            party="doctor",
            flow_run_id=flow_run_id,
            initiator_id=initiator_id,
            dialog_key=case.id,
            contact_id=case.contact_id,
            context={"case_id": case.id},
        ),
    )


def _tool_context(
    *,
    bot: Bot,
    container: AsyncContainer,
    telegram_id: int,
    contact_id: int,
    case_id: int,
    confirmed: bool,
) -> ToolContext:
    """`case_id` + `contact_id` are CODE-supplied here and nowhere else (F-Z8a);
    `confirmed` unlocks `record_response` ONLY on the ✅ turn."""
    return ToolContext(
        telegram_id=telegram_id,
        role=None,  # a doctor has no managers row
        bot=bot,
        container=container.parent_container or container,
        surface=Surface.DOCTOR_OPERATOR,
        contact_id=contact_id,
        case_id=case_id,
        confirmed=confirmed,
    )


async def _enter_dialog(state: FSMContext, turn: DoctorTurn) -> dict[str, Any]:
    """Seed the FSM on the first line of a dialog and log its start."""
    data = await state.get_data()
    if await state.get_state() is not None:
        return data
    flow_run_id = str(uuid4())
    await state.set_state(BrainDialogSG.in_dialog)
    data = {
        "case_id": turn.case.id,
        "contact_id": turn.case.contact_id,
        "first_turn_done": False,
        "flow_run_id": flow_run_id,
        "dialog_msg_ids": [],
    }
    await state.set_data(data)
    logger.info(
        "doctor_dialog_started",
        case_id=turn.case.id,
        contact_id=turn.case.contact_id,
        flow_run_id=flow_run_id,
    )
    return data


def create_doctor_dialog_router() -> Router:
    """Build the doctor topic-dialog router (name='doctor_dialog')."""
    router = Router(name="doctor_dialog")

    @router.message(F.text, StateFilter(None, BrainDialogSG.in_dialog))
    @inject
    async def on_doctor_dialog_text(
        msg: Message,
        state: FSMContext,
        dishka_container: AsyncContainer,
        dialog: FromDishka[DoctorDialogService],
        manager: FromDishka[DoctorOperatorProcessManager],
    ) -> None:
        await _run_text_turn(msg, state, dishka_container, dialog, manager)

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
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
        bot = cb.bot  # narrowed once — the closures below capture it
        topic = await dialog.case_for_topic(
            chat_id=cb.message.chat.id, thread_id=cb.message.message_thread_id
        )
        if topic is None:
            return
        case = topic.case
        thread_id = cb.message.message_thread_id or 0
        force_ru()

        data = await state.get_data()
        flow_run_id = str(data.get("flow_run_id", ""))
        log_extra: dict[str, Any] = {
            "flow_run_id": flow_run_id,
            "case_id": case.id,
            "contact_id": case.contact_id,
        }
        await _flash_toast(cb, callback_answer, data)

        tool_context = _tool_context(
            bot=cb.bot,
            container=dishka_container,
            telegram_id=cb.from_user.id,
            contact_id=case.contact_id,
            case_id=case.id,
            confirmed=True,  # ONLY the ✅ turn unlocks record_response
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
                operator_id=cb.from_user.id,
                capture_outcome=DialogOutcome.CONFIRMED,
            )
            logger.info("doctor_dialog_confirmed", **log_extra)
            logger.info("doctor_dialog_completed", **log_extra)

        # A missing outcome (the tool refused) → the engine posts the banner and
        # reopens input; the interrogation continues where it stopped.
        await confirm_turn(
            _deps(
                topic,
                bot=cb.bot,
                manager=manager,
                state=state,
                thread_id=thread_id,
                flow_run_id=flow_run_id,
                initiator_id=cb.from_user.id,
            ),
            tool_context=tool_context,
            outcome_ok=outcome_ok,
            on_success=_on_success,
            log_extra=log_extra,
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
        await leave_claude_surface(case_id, (manager,), operator_id=cb.from_user.id)
        logger.info(
            "doctor_dialog_cancelled",
            case_id=case_id,
            flow_run_id=str(data.get("flow_run_id", "")),
        )

    return router


async def _run_text_turn(
    msg: Message,
    state: FSMContext,
    dishka_container: AsyncContainer,
    dialog: DoctorDialogService,
    manager: DoctorOperatorProcessManager,
) -> None:
    """One doctor line → one brain turn (the first one carries the whole picture)."""
    assert msg.from_user is not None
    assert msg.bot is not None
    topic = await dialog.case_for_topic(
        chat_id=msg.chat.id, thread_id=msg.message_thread_id
    )
    if topic is None:
        # The General thread (no girl-less dialog in ф5 — C26) or plain chatter
        # in a dead topic.
        return
    force_ru()

    data = await state.get_data()
    turn = await dialog.compose_turn(
        topic=topic,
        telegram_id=msg.from_user.id,
        text=msg.text or "",
        reply_quote=(
            msg.reply_to_message.text
            if msg.reply_to_message is not None and msg.reply_to_message.text
            else None
        ),
        first_turn=not data.get("first_turn_done"),
    )
    if turn is None:
        return
    data = await _enter_dialog(state, turn)
    flow_run_id = str(data.get("flow_run_id", ""))
    log_extra: dict[str, Any] = {
        "flow_run_id": flow_run_id,
        "case_id": turn.case.id,
        "contact_id": turn.case.contact_id,
    }
    await state.update_data(
        dialog_msg_ids=[*data.get("dialog_msg_ids", []), msg.message_id],
        first_turn_done=True,
    )
    logger.info("doctor_dialog_turn", input=turn.input_line, **log_extra)
    await dialog.touch(turn.case.id)
    await feed_input(
        _deps(
            topic,
            bot=msg.bot,
            manager=manager,
            state=state,
            thread_id=msg.message_thread_id or 0,
            flow_run_id=flow_run_id,
            initiator_id=msg.from_user.id,
        ),
        prompt=turn.prompt,
        tool_context=_tool_context(
            bot=msg.bot,
            container=dishka_container,
            telegram_id=msg.from_user.id,
            contact_id=turn.case.contact_id,
            case_id=turn.case.id,
            confirmed=False,
        ),
        log_extra=log_extra,
    )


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
