"""Lab Q&A composer — the lab-side `brain_dialog` adapter (1d Task 15; ф5а T10).

An operator's TEXT message in a live girl-topic (or the general «Анализы» thread)
enters the dialog — the message IS the entry, no screen. Handlers are ENQUEUE-ONLY
(§4.18-A6): the text handler resolves whether to accept the line, retires live
keyboards (A4), and submits it to the per-topic conductor; the batch runner
(`runner.py`) composes the prompt and drives the engine. On ✅ the commit is PURE
CODE (C-Exec-6 — this surface has no MCP tools), run OFF-handler under the topic
lock: post the body into the topic, write the sink event (girl topics only — the
general topic is DELIVER-ONLY, C26), delete the drafts, keep the final message.

Dialog keys (C4): girl topic → `send_id`; general topic → `-lab_id`.
Media in topics keep the intake path (C-Exec-7 — board router wins first).
"""

from __future__ import annotations

import contextlib
import json
from typing import Any

import structlog
from aiogram import F, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig
from apps.lab.features.board.render import force_uz
from apps.lab.features.dialog.runner import _cfg_for_chat
from apps.lab.features.dialog.templates import LabDialogTemplates
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import (
    SYNTHETIC_CONFIRM_PRESS,
    TopicKey,
    TopicLine,
    TopicTurnConductor,
)
from libs.lab_link import CandidateLabSink
from libs.llm.capture.model import DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.models.enums import Surface
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.direct_address import is_direct_address
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import GENERAL_THREAD_ID

logger = structlog.get_logger(__name__)


async def _retire_live_keyboards(
    msg: Message, state: FSMContext, sender: GroupSender
) -> None:
    """A4: new input retires every earlier keyboard the moment it lands — via the
    GroupSender (every lab group edit rides it; drift-lock §5.10). 400s suppressed
    (already-stripped / user messages in the ledger)."""
    data = await state.get_data()
    # Transient-complete per error-handling.md §5: a Telegram blip while
    # stripping an OLD keyboard must never abort ingesting the NEW line.
    for mid in data.get("dialog_msg_ids", []):
        with contextlib.suppress(
            TelegramBadRequest, TelegramNetworkError, TelegramServerError
        ):
            await sender.edit_message_reply_markup(msg.chat.id, int(mid), None)


def create_lab_dialog_router() -> Router:  # noqa: C901, PLR0915
    router = Router(name="lab_dialog")

    @router.message(F.text, StateFilter(None, BrainDialogSG))
    @inject
    async def on_lab_dialog_text(
        msg: Message,
        state: FSMContext,
        registry: FromDishka[dict[int, LabConfig]],
        repo: FromDishka[LabRepository],
        conductor: FromDishka[TopicTurnConductor],
        sender: FromDishka[GroupSender],
    ) -> None:
        # Enqueue-only (§4.18-A6). The cfg + General/girl-topic accept-check stays
        # here (it decides only whether to take the line); the send SNAPSHOT
        # lookup for composition moves to the runner.
        assert msg.from_user is not None
        assert msg.bot is not None
        cfg = _cfg_for_chat(registry, msg.chat.id)
        if cfg is None:
            return
        thread_id = msg.message_thread_id
        # F-2A-1: real General messages arrive with message_thread_id=None. A girl
        # topic with no live send is plain group chatter — ignore it.
        is_girl_topic = thread_id is not None and thread_id != GENERAL_THREAD_ID
        if is_girl_topic and await repo.by_thread(thread_id) is None:  # type: ignore[arg-type]
            return
        force_uz()
        await _retire_live_keyboards(msg, state, sender)
        line = TopicLine(
            message_id=msg.message_id,
            from_id=msg.from_user.id,
            text=msg.text or "",
            surface=Surface.LAB_OPERATOR.value,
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
            TopicKey(chat_id=msg.chat.id, thread_id=thread_id),
            line,
            urgent=await is_direct_address(msg),
        )

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
    )
    @inject
    async def on_lab_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        registry: FromDishka[dict[int, LabConfig]],
        sink: FromDishka[CandidateLabSink],
        manager: FromDishka[LabDialogProcessManager],
        sender: FromDishka[GroupSender],
        conductor: FromDishka[TopicTurnConductor],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
        bot = cb.bot  # narrowed; the closures below keep the narrowing
        message = cb.message
        presser_id = cb.from_user.id
        cfg = _cfg_for_chat(registry, cb.message.chat.id)
        if cfg is None:
            # Config gone between dialog start and the press — rare, never silent.
            logger.info("lab_confirm_dropped_no_config", chat_id=cb.message.chat.id)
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
        force_uz()
        key = TopicKey(chat_id=cb.message.chat.id, thread_id=thread_id)

        async def _confirm_stale() -> None:
            # ф6 T15 (§4.13): the ✅ arrived after new lines — honest toast, pull
            # the pressed keyboard, and re-queue the press as an INPUT line so the
            # brain re-presents a fresh confirm instead of a ghost commit.
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=LabDialogTemplates.confirm_stale())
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
                    surface=Surface.LAB_OPERATOR.value,
                    ts=now_tashkent().isoformat(),
                ),
            )
            logger.info("topic_confirm_skipped_stale", send_id=data.get("send_id"))
            logger.info(
                "synthetic_confirm_line_enqueued", send_id=data.get("send_id")
            )

        # Pre-check FIRST, before any toast (§4.13).
        if not await conductor.try_begin_exclusive(key):
            await _confirm_stale()
            return

        async def _confirm_body() -> None:
            # The commit runs OFF-handler under the topic lock (§4.18). The
            # internal size check is the TOCTOU belt for a line landing between
            # the pre-check and this submit — skip stale like the exit below.
            if await conductor.queue.size(key) > 0:
                logger.info("topic_confirm_skipped_stale", send_id=data.get("send_id"))
                return
            await _commit_lab_verdict(
                cb=cb,
                cfg=cfg,
                state=state,
                data=data,
                sink=sink,
                sender=sender,
                manager=manager,
            )

        if not conductor.submit_exclusive(key, _confirm_body):
            await _confirm_stale()

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def on_lab_edit(cb: CallbackQuery, state: FSMContext) -> None:
        # Buttonless composer: a typed correction IS the edit.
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
        assert cb.from_user is not None
        cfg = _cfg_for_chat(registry, cb.message.chat.id)
        if cfg is None:
            logger.info("lab_cancel_dropped_no_config", chat_id=cb.message.chat.id)
            return
        data = await state.get_data()
        send_id = data.get("send_id")
        draft_ids = [int(i) for i in data.get("dialog_msg_ids", [])]
        await delete_messages_chunked(cb.bot, cfg.group_id, draft_ids)
        await state.clear()
        await leave_claude_surface(
            (-cfg.lab_id if send_id is None else int(send_id)),
            (manager,),
            operator_id=int(data.get("initiator_id") or cb.from_user.id),
        )
        logger.info(
            "lab_dialog_cancelled",
            lab_id=cfg.lab_id,
            send_id=send_id,
            flow_run_id=str(data.get("flow_run_id", "")),
        )

    return router


async def _commit_lab_verdict(
    *,
    cb: CallbackQuery,
    cfg: LabConfig,
    state: FSMContext,
    data: dict[str, Any],
    sink: CandidateLabSink,
    sender: GroupSender,
    manager: LabDialogProcessManager,
) -> None:
    """C-Exec-6 pure-code commit: post the final text, write the sink event (girl
    topics only), delete drafts, end the dialog."""
    assert cb.from_user is not None
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)
    bot = cb.bot
    thread_id = cb.message.message_thread_id
    # The composer-confirm fires only inside a girl topic (general is deliver-only,
    # C26), so the message always carries a thread id.
    assert thread_id is not None
    body = str(data.get("confirm_body") or "")
    text_ru = ""
    with contextlib.suppress(ValueError, TypeError):
        facts = json.loads(str(data.get("confirm_facts") or "{}"))
        if isinstance(facts, dict):
            text_ru = str(facts.get("text_ru", "") or "")
    send_id = data.get("send_id")
    contact_id = data.get("contact_id")
    flow_run_id = str(data.get("flow_run_id", ""))
    final = await sender.send_message(
        cfg.group_id, message_thread_id=thread_id, text=body, parse_mode=None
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
            # The posted answer stays visible; the manager's badge did NOT light —
            # keep the dialog open so ✅ can be retried, and page the topic
            # (logging.md §5 — never silent).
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
    draft_ids = [int(i) for i in data.get("dialog_msg_ids", [])]
    await delete_messages_chunked(bot, cfg.group_id, draft_ids)
    await state.clear()
    await leave_claude_surface(
        (-cfg.lab_id if send_id is None else int(send_id)),
        (manager,),
        operator_id=int(data.get("initiator_id") or cb.from_user.id),
        capture_outcome=DialogOutcome.CONFIRMED,
    )
    logger.info(
        "lab_dialog_completed",
        flow_run_id=flow_run_id,
        lab_id=cfg.lab_id,
        send_id=send_id,
    )
