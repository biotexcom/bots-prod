"""The doctor's topic talks — the doctor-side `brain_dialog` adapter (ф5 §4.4).

A text line in a girl's personal topic enters the dialog: the message IS the
entry, there is no screen to open. The first turn carries the whole picture
(PLACE / HISTORY / STATE / INPUT — rebuilt from the DB, K-6 pattern), every later
turn carries only the next line. Every line is speaker-attributed (§4.18-A1), so
the brain knows who is talking and in what role.

The ✅ confirm handler ships with the commit chain (Task 11); this module owns the
text turns, the media catch-all and the cancel/edit ends of the dialog.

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
from aiogram import F, Router, flags
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.doctor.config import DoctorRegistry
from apps.doctor.features.board.render import force_ru
from apps.doctor.features.dialog.templates import DoctorDialogTemplates
from apps.doctor.models.case import DoctorCase
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict
from apps.doctor.services.speakers import resolve_speaker, speaker_prefix
from apps.doctor.services.verdict_context import build_verdict_state
from libs.doctor_link import CaseHistoryReader
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    confirm_turn,
    feed_input,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.lab_link import CollectedSetReader
from libs.llm.capture.model import DialogMeta, DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import Surface
from libs.repositories.protocols import ManagerAuthChecker
from libs.telegram.delete_messages import delete_messages_chunked
from libs.templates.flows import FlowPrompts
from libs.topics.topic_service import GENERAL_THREAD_ID

logger = structlog.get_logger(__name__)

_PROGRAM_RU: dict[str, str] = {
    "surrogate": "суррогатное материнство (сурмама)",
    "surrogate_donor": "сурмама и донор",
    "donor": "донорство",
}


def create_doctor_dialog_router() -> Router:
    """Build the doctor topic-dialog router (name='doctor_dialog')."""
    router = Router(name="doctor_dialog")

    @router.message(F.text, StateFilter(None, BrainDialogSG.in_dialog))
    @inject
    async def on_doctor_dialog_text(
        msg: Message,
        state: FSMContext,
        dishka_container: AsyncContainer,
        registry: FromDishka[DoctorRegistry],
        case_repo: FromDishka[DoctorCaseRepository],
        registry_repo: FromDishka[DoctorRegistryRepository],
        checker: FromDishka[ManagerAuthChecker],
        history: FromDishka[CaseHistoryReader],
        collected: FromDishka[CollectedSetReader],
        manager: FromDishka[DoctorOperatorProcessManager],
    ) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        cfg = registry.config_for(msg.chat.id)
        thread_id = msg.message_thread_id
        if cfg is None:
            return
        if thread_id is None or thread_id == GENERAL_THREAD_ID:
            # C26 status quo: ф5 registers NO girl-less General dialog.
            return
        case = await case_repo.by_thread(
            thread_id, doctor_ids=registry.doctor_ids(cfg.tg_group_id)
        )
        if case is None:
            return  # plain chatter in a dead topic
        force_ru()

        speaker = await resolve_speaker(
            registry,
            registry_repo,
            checker,
            tg_group_id=cfg.tg_group_id,
            group_db_id=cfg.group_db_id,
            telegram_id=msg.from_user.id,
        )
        if speaker is None:
            # The guard already blocked strangers — defence in depth.
            logger.warning(
                "doctor_dialog_speaker_unknown",
                case_id=case.id,
                manager_id=msg.from_user.id,
            )
            return

        data = await state.get_data()
        if await state.get_state() is None:
            flow_run_id = str(uuid4())
            await state.set_state(BrainDialogSG.in_dialog)
            data = {
                "case_id": case.id,
                "contact_id": case.contact_id,
                "first_turn_done": False,
                "flow_run_id": flow_run_id,
                "dialog_msg_ids": [],
            }
            await state.set_data(data)
            logger.info(
                "doctor_dialog_started",
                case_id=case.id,
                contact_id=case.contact_id,
                flow_run_id=flow_run_id,
            )
        flow_run_id = str(data.get("flow_run_id", ""))
        log_extra: dict[str, Any] = {
            "flow_run_id": flow_run_id,
            "case_id": case.id,
            "contact_id": case.contact_id,
        }
        await state.update_data(
            dialog_msg_ids=[*data.get("dialog_msg_ids", []), msg.message_id]
        )

        prefixed = speaker_prefix(speaker, msg.text or "")
        reply_quote = (
            msg.reply_to_message.text
            if msg.reply_to_message is not None and msg.reply_to_message.text
            else None
        )
        if not data.get("first_turn_done"):
            prompt = await _first_turn_prompt(
                case=case,
                case_repo=case_repo,
                registry=registry,
                history=history,
                collected=collected,
                prefixed=prefixed,
            )
            await state.update_data(first_turn_done=True)
        elif reply_quote:
            prompt = f"INPUT: {prefixed}\nREPLY-TO: {reply_quote}"
        else:
            prompt = f"INPUT: {prefixed}"

        app_container = dishka_container.parent_container or dishka_container
        tool_context = ToolContext(
            telegram_id=msg.from_user.id,
            role=None,  # a doctor has no managers row
            bot=msg.bot,
            container=app_container,
            surface=Surface.DOCTOR_OPERATOR,
            contact_id=case.contact_id,
            case_id=case.id,  # CODE-supplied — never a model arg (F-Z8a)
        )
        deps = BrainTurnDeps(
            bot=msg.bot,
            manager=manager,
            state=state,
            target=DialogTarget(chat_id=cfg.tg_group_id, thread_id=thread_id),
            dialog_key=case.id,
            output_language="ru",
            capture_meta=DialogMeta(
                surface=Surface.DOCTOR_OPERATOR,
                party="doctor",
                flow_run_id=flow_run_id,
                initiator_id=msg.from_user.id,
                dialog_key=case.id,
                contact_id=case.contact_id,
                context={"case_id": case.id},
            ),
        )
        logger.info("doctor_dialog_turn", input=prefixed, **log_extra)
        await case_repo.touch_activity(case.id)  # keep the 12h sweep off a live talk
        await feed_input(
            deps, prompt=prompt, tool_context=tool_context, log_extra=log_extra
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
        registry: FromDishka[DoctorRegistry],
        case_repo: FromDishka[DoctorCaseRepository],
        board: FromDishka[DoctorBoardService],
        manager: FromDishka[DoctorOperatorProcessManager],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
        cfg = registry.config_for(cb.message.chat.id)
        thread_id = cb.message.message_thread_id
        if cfg is None or thread_id is None:
            return
        case = await case_repo.by_thread(
            thread_id, doctor_ids=registry.doctor_ids(cfg.tg_group_id)
        )
        if case is None:
            return
        force_ru()

        data = await state.get_data()
        flow_run_id = str(data.get("flow_run_id", ""))
        log_extra: dict[str, Any] = {
            "flow_run_id": flow_run_id,
            "case_id": case.id,
            "contact_id": case.contact_id,
        }
        # The ✅ toast fires NOW — the brain pre-composed it on the confirm turn;
        # the outcome arrives a model-turn later, past Telegram's answer window.
        toast = str(data.get("confirm_toast") or "") or FlowPrompts.brain_doing()
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=toast)
        callback_answer.disable()
        with contextlib.suppress(TelegramBadRequest):
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.message.chat.id,
                message_id=cb.message.message_id,
                reply_markup=None,
            )

        app_container = dishka_container.parent_container or dishka_container
        tool_context = ToolContext(
            telegram_id=cb.from_user.id,
            role=None,
            bot=cb.bot,
            container=app_container,
            surface=Surface.DOCTOR_OPERATOR,
            contact_id=case.contact_id,
            case_id=case.id,
            confirmed=True,  # ONLY the ✅ turn unlocks record_response
        )

        async def outcome_ok() -> bool:
            # The tool sets this strictly AFTER the candidate event was written
            # — the brain's words are never the truth (Clarify 4).
            return tool_context.signals.verdict_committed

        async def _on_success() -> None:
            fresh = await state.get_data()
            signals = tool_context.signals
            await board.commit_verdict_surface(
                case_id=case.id,
                thread_id=thread_id,
                verdict=RecordedVerdict(
                    text=str(fresh.get("confirm_body") or ""),
                    kind=signals.verdict_kind or "",
                    has_treatment=signals.verdict_has_treatment,
                    has_analyses=signals.verdict_has_analyses,
                ),
                draft_ids=[int(i) for i in fresh.get("dialog_msg_ids", [])],
                actor_id=cb.from_user.id,
                bot=cb.bot,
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

        deps = BrainTurnDeps(
            bot=cb.bot,
            manager=manager,
            state=state,
            target=DialogTarget(chat_id=cfg.tg_group_id, thread_id=thread_id),
            dialog_key=case.id,
            output_language="ru",
            capture_meta=DialogMeta(
                surface=Surface.DOCTOR_OPERATOR,
                party="doctor",
                flow_run_id=flow_run_id,
                initiator_id=cb.from_user.id,
                dialog_key=case.id,
                contact_id=case.contact_id,
                context={"case_id": case.id},
            ),
        )
        # A missing outcome (the tool refused) → the engine posts the banner and
        # reopens input; the interrogation continues where it stopped.
        await confirm_turn(
            deps,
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
        await leave_claude_surface(
            case_id, (manager,), operator_id=cb.from_user.id
        )
        logger.info(
            "doctor_dialog_cancelled",
            case_id=case_id,
            flow_run_id=str(data.get("flow_run_id", "")),
        )

    return router


async def _first_turn_prompt(
    *,
    case: DoctorCase,
    case_repo: DoctorCaseRepository,
    registry: DoctorRegistry,
    history: CaseHistoryReader,
    collected: CollectedSetReader,
    prefixed: str,
) -> str:
    """PLACE / HISTORY / STATE / INPUT — the whole picture, rebuilt from the DB
    once per dialog (K-6: injecting it on every turn would re-anchor stale facts)."""
    snapshot = await case_repo.read_snapshot(case.id)
    header = snapshot.header
    latest = snapshot.rounds[-1] if snapshot.rounds else None
    cs = await collected.collected_set(latest.send_id if latest else 0)
    facts = await history.case_brain_facts(case.contact_id)
    duty = registry.routing_duty_for_doctor(case.doctor_id)
    program = header.program if header is not None else cs.program
    name = (
        (header.passport_name or header.girl_name)
        if header is not None
        else (cs.passport_name or "—")
    )
    state_block = build_verdict_state(
        case=case,
        snapshot=snapshot,
        cs=cs,
        facts=facts,
        duty=duty.value if duty is not None else "surrogate_verdict",  # type: ignore[arg-type]
    )
    return (
        f"PLACE: {name} · {_PROGRAM_RU.get(program, program)}\n"
        f"HISTORY:\n{facts.history}\n"
        f"STATE:\n{state_block}\n"
        f"INPUT: {prefixed}"
    )
