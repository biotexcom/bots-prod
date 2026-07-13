"""Lab Q&A composer — the lab-side `brain_dialog` adapter (1d Task 15, №7/№9).

An operator's TEXT message in a live girl-topic (or the general «❓ Общие
вопросы» topic) enters the dialog — the message IS the entry, no screen. The
composer brain cleans/translates and answers with a confirm whose BODY is the
final UZ text and whose `[[FACTS:]]` line carries the RU translation. On ✅
the commit is PURE CODE (C-Exec-6 — this surface has no MCP tools): post the
body into the topic, write the sink event (girl topics only — the general
topic is DELIVER-ONLY, C26), delete the drafts, keep the final message.

Dialog keys (C4): girl topic → `send_id`; general topic → `-lab_id`.
Media in topics keep the intake path (C-Exec-7 — board router wins first).
"""

from __future__ import annotations

import contextlib
import json
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import structlog
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig
from apps.lab.features.board.render import force_uz
from apps.lab.features.dialog.templates import LabDialogTemplates
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    feed_input,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.lab_link import CandidateLabSink
from libs.llm.capture.model import DialogMeta, DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import Surface
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend

logger = structlog.get_logger(__name__)


def _cfg_for_chat(registry: dict[int, LabConfig], chat_id: int) -> LabConfig | None:
    return next((c for c in registry.values() if c.group_id == chat_id), None)


def _first_turn_prompt(*, place: str, input_text: str, reply: str | None) -> str:
    parts = ["ROLE: lab-dialog", f"PLACE: {place}", f"INPUT: {input_text}"]
    if reply:
        parts.append(f"REPLY-TO: {reply}")
    return "\n".join(parts)


def create_lab_dialog_router() -> Router:  # noqa: C901, PLR0915
    router = Router(name="lab_dialog")

    @router.message(F.text, StateFilter(None, BrainDialogSG.in_dialog))
    @inject
    async def on_lab_dialog_text(
        msg: Message,
        state: FSMContext,
        dishka_container: AsyncContainer,
        registry: FromDishka[dict[int, LabConfig]],
        repo: FromDishka[LabRepository],
        manager: FromDishka[LabDialogProcessManager],
    ) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        cfg = _cfg_for_chat(registry, msg.chat.id)
        thread_id = msg.message_thread_id
        if cfg is None:
            return
        send: LabSend | None = None
        # F-2A-1: real General messages arrive with message_thread_id=None (never
        # 1). The old `thread_id is None: return` killed General Q&A and the `== 1`
        # branch was dead — detect General by `is None` (GENERAL_THREAD_ID stays the
        # internal sentinel for topic-entity ops).
        if thread_id is None or thread_id == GENERAL_THREAD_ID:
            # item 15: girl-less general Q&A now lives in the General «Анализы»
            # thread (1) alongside the board — the separate «❓ Общие вопросы»
            # topic is retired. The guard passes operator TEXT here through.
            dialog_key = -cfg.lab_id  # C4: unique per manager instance
            place = "general questions"
        else:
            send = await repo.by_thread(thread_id)
            if send is None:
                return  # not a live girl topic — plain group chatter
            dialog_key = send.id
            # The girl's name lives in the typed snapshot (LAB2 shape).
            passport_name = send.snapshot.get("passport_name") or "—"
            place = f"{passport_name} · {send.program}"
        force_uz()
        data = await state.get_data()
        if await state.get_state() is None:
            flow_run_id = str(uuid4())
            await state.set_state(BrainDialogSG.in_dialog)
            data = {
                "send_id": send.id if send is not None else None,
                "contact_id": send.contact_id if send is not None else None,
                "first_turn_done": False,
                "flow_run_id": flow_run_id,
                "dialog_msg_ids": [],
            }
            await state.set_data(data)
            logger.info(
                "lab_dialog_started",
                lab_id=cfg.lab_id,
                send_id=data["send_id"],
                flow_run_id=flow_run_id,
            )
        flow_run_id = str(data.get("flow_run_id", ""))
        log_extra: dict[str, Any] = {
            "flow_run_id": flow_run_id,
            "lab_id": cfg.lab_id,
            "send_id": data.get("send_id"),
        }
        # The operator's raw draft joins the cleanup list FIRST; a reply
        # target (the manager's posted question) anchors the Q↔A pair (C12).
        updates: dict[str, Any] = {
            "dialog_msg_ids": [*data.get("dialog_msg_ids", []), msg.message_id],
        }
        if msg.reply_to_message is not None:
            updates["reply_target"] = msg.reply_to_message.message_id
        await state.update_data(**updates)

        input_text = msg.text or ""
        reply_quote = (
            msg.reply_to_message.text
            if msg.reply_to_message is not None and msg.reply_to_message.text
            else None
        )
        if not data.get("first_turn_done"):
            prompt = _first_turn_prompt(
                place=place, input_text=input_text, reply=reply_quote
            )
            await state.update_data(first_turn_done=True)
        elif reply_quote:
            prompt = f"INPUT: {input_text}\nREPLY-TO: {reply_quote}"
        else:
            prompt = f"INPUT: {input_text}"

        app_container = dishka_container.parent_container or dishka_container
        tool_context = ToolContext(
            telegram_id=msg.from_user.id,
            role=None,  # whitelisted operator — no managers row (1c C3)
            bot=msg.bot,
            container=app_container,
            surface=Surface.LAB_OPERATOR,
        )
        deps = BrainTurnDeps(
            bot=msg.bot,
            manager=manager,
            state=state,
            target=DialogTarget(chat_id=cfg.group_id, thread_id=thread_id),
            dialog_key=dialog_key,
            output_language="uz",
            capture_meta=DialogMeta(  # ф2: topic-keyed lab dialog (dialog_key, C4)
                surface=Surface.LAB_OPERATOR,
                party="lab",
                flow_run_id=flow_run_id,
                initiator_id=msg.from_user.id,
                dialog_key=dialog_key,
                contact_id=(
                    int(data["contact_id"]) if data.get("contact_id") else None
                ),
                context={"send_id": data.get("send_id"), "lab_id": cfg.lab_id},
            ),
        )
        logger.info("lab_dialog_turn", input=input_text, **log_extra)
        await feed_input(
            deps, prompt=prompt, tool_context=tool_context, log_extra=log_extra
        )

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
    )
    @inject
    async def on_lab_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        dishka_container: AsyncContainer,
        registry: FromDishka[dict[int, LabConfig]],
        sink: FromDishka[CandidateLabSink],
        manager: FromDishka[LabDialogProcessManager],
        sender: FromDishka[GroupSender],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
        cfg = _cfg_for_chat(registry, cb.message.chat.id)
        if cfg is None:
            return
        thread_id = cb.message.message_thread_id
        # The composer-confirm fires only inside a girl topic (general is
        # deliver-only, C26), so the message always carries a thread id.
        assert thread_id is not None
        data = await state.get_data()
        body = str(data.get("confirm_body") or "")
        if not body.strip():
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=LabDialogTemplates.edit_hint())
            return
        text_ru = ""
        with contextlib.suppress(ValueError, TypeError):
            facts = json.loads(str(data.get("confirm_facts") or "{}"))
            if isinstance(facts, dict):
                text_ru = str(facts.get("text_ru", "") or "")
        send_id = data.get("send_id")
        contact_id = data.get("contact_id")
        flow_run_id = str(data.get("flow_run_id", ""))
        force_uz()
        # C-Exec-6: pure-code commit — post the final text, then the sink
        # event (girl topics only; the general topic is DELIVER-ONLY, C26).
        final = await sender.send_message(
            cfg.group_id,
            message_thread_id=thread_id,
            text=body,
            parse_mode=None,
        )
        if contact_id is not None and send_id is not None:
            try:
                await sink.lab_message(
                    contact_id=int(contact_id),
                    send_id=int(send_id),
                    text_uz=body,
                    text_ru=text_ru,
                    file_ids=[],
                    reply_to_message_id=(
                        int(data["reply_target"]) if data.get("reply_target") else None
                    ),
                    created_by=cb.from_user.id,
                )
            except Exception:
                # The posted answer stays visible; the manager's badge did NOT
                # light — keep the dialog open so ✅ can be retried, and page
                # the topic (logging.md §5 — never silent).
                logger.exception(
                    "lab_dialog_sink_failed",
                    flow_run_id=flow_run_id,
                    lab_id=cfg.lab_id,
                    send_id=send_id,
                )
                with contextlib.suppress(TelegramBadRequest):
                    await cb.answer(
                        text=LabDialogTemplates.commit_failed(), show_alert=True
                    )
                return
        logger.info(
            "lab_dialog_confirmed",
            flow_run_id=flow_run_id,
            lab_id=cfg.lab_id,
            send_id=send_id,
            message_id=final.message_id,
        )
        # Ending: drafts + confirm/UI die, the final posted message stays
        # (the card-shaped collapse is not forced onto a topic — plan Task 15).
        draft_ids = [int(i) for i in data.get("dialog_msg_ids", [])]
        await delete_messages_chunked(cb.bot, cfg.group_id, draft_ids)
        await state.clear()
        await leave_claude_surface(
            (-cfg.lab_id if send_id is None else int(send_id)),
            (manager,),
            operator_id=cb.from_user.id,  # ф3 Variant A: the operator who confirmed
            capture_outcome=DialogOutcome.CONFIRMED,  # ф2: ✅ closes lab dialog
        )
        logger.info(
            "lab_dialog_completed",
            flow_run_id=flow_run_id,
            lab_id=cfg.lab_id,
            send_id=send_id,
        )

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def on_lab_edit(cb: CallbackQuery, state: FSMContext) -> None:
        # Buttonless composer: a typed correction IS the edit (handlers.md
        # §34-style state filter above keeps sibling flows unaffected).
        force_uz()
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=LabDialogTemplates.edit_hint())

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_lab_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        registry: FromDishka[dict[int, LabConfig]],
        manager: FromDishka[LabDialogProcessManager],
    ) -> None:
        assert cb.bot is not None
        assert cb.message is not None
        cfg = _cfg_for_chat(registry, cb.message.chat.id)
        if cfg is None:
            return
        data = await state.get_data()
        send_id = data.get("send_id")
        draft_ids = [int(i) for i in data.get("dialog_msg_ids", [])]
        await delete_messages_chunked(cb.bot, cfg.group_id, draft_ids)
        await state.clear()
        await leave_claude_surface(
            (-cfg.lab_id if send_id is None else int(send_id)),
            (manager,),
            operator_id=cb.from_user.id,  # ф3 Variant A: the operator who cancelled
        )
        logger.info(
            "lab_dialog_cancelled",
            lab_id=cfg.lab_id,
            send_id=send_id,
            flow_run_id=str(data.get("flow_run_id", "")),
        )

    return router
