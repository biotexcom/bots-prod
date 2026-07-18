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
from aiogram import Bot, F, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig
from apps.lab.features.board.render import force_uz
from apps.lab.features.dialog.runner import _cfg_for_chat
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.observer_proposals import (
    ProposalFate,
    ProposalPressSide,
    ProposalRow,
    collect_dialog_screen_ids,
    resolve_pending_row,
    write_confirmed_fate,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.lab_link import CandidateLabSink
from libs.llm.capture.model import DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.models.enums import Surface
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.direct_address import is_direct_address
from libs.telegram.group_sender import GroupSender
from libs.templates.observer import ObserverTemplates
from libs.templates.topic_group import TopicGroupTemplates
from libs.topics.topic_service import GENERAL_THREAD_ID

logger = structlog.get_logger(__name__)


async def _delete_dialog_screen(
    bot: Bot,
    proposals: ProposalPressSide,
    group_id: int,
    data: dict[str, Any],
    *,
    thread_id: int | None,
    pressed_msg_id: int,
    proposal_msg_id: int | None,
) -> int:
    """Delete-at-press (owner revision 2026-07-18): the screen + every bot
    draft + the topic's tracked evidence-album ids (f8b §4.9) leave the group
    NOW. Returns how many were deleted (mirrors the doctor-side
    `_delete_dialog_screen`; shared here by ✅ and ◀)."""
    album_ids = await proposals.album_ids_for_topic(group_id, thread_id)
    ids = collect_dialog_screen_ids(
        data,
        pressed_msg_id=pressed_msg_id,
        proposal_msg_id=proposal_msg_id,
        album_ids=album_ids,
    )
    await delete_messages_chunked(bot, group_id, ids)
    return len(ids)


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


def create_lab_dialog_router() -> Router:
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
        conductor: FromDishka[TopicTurnConductor],
        dishka_container: AsyncContainer,
    ) -> None:
        await _run_lab_confirm(
            cb, state, registry, sink, manager, conductor, dishka_container
        )

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    @inject
    async def on_lab_edit(
        cb: CallbackQuery,
        state: FSMContext,
        registry: FromDishka[dict[int, LabConfig]],
        dishka_container: AsyncContainer,
    ) -> None:
        # ✏️ operator-only (f8a §4.1): a non-operator's edit is refused with the
        # no-access toast; a legal operator's ✏️ stays a silent no-op (the typed
        # correction remains the edit; the middleware auto-answers).
        force_uz()
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
        cfg = _cfg_for_chat(registry, cb.message.chat.id)
        if cfg is None:
            return
        await _require_lab_operator(cb, cfg, dishka_container)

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
        conductor: FromDishka[TopicTurnConductor],
        dishka_container: AsyncContainer,
    ) -> None:
        await _run_lab_cancel(cb, state, registry, manager, conductor, dishka_container)

    return router


async def _run_lab_cancel(
    cb: CallbackQuery,
    state: FSMContext,
    registry: dict[int, LabConfig],
    manager: LabDialogProcessManager,
    conductor: TopicTurnConductor,
    dishka_container: AsyncContainer,
) -> None:
    """◀ — operator gate, delete-at-press, then the fate write under the topic
    lock (owner revision 2026-07-18 + post-work reviewer blocker): a ◀ racing an
    in-flight ✅ body waits for it and finds the dialog already closed."""
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    assert cb.from_user is not None
    bot = cb.bot  # narrowed once — the closure below captures it
    cfg = _cfg_for_chat(registry, cb.message.chat.id)
    if cfg is None:
        logger.info("lab_cancel_dropped_no_config", chat_id=cb.message.chat.id)
        return
    # ◀ operator-only (f8a §4.1): a non-operator's cancel is refused BEFORE
    # any fate write / draft delete.
    if not await _require_lab_operator(cb, cfg, dishka_container):
        return
    data = await state.get_data()
    presser_id = cb.from_user.id
    proposals = await dishka_container.get(ProposalPressSide)
    chat_id = cb.message.chat.id
    thread_id = cb.message.message_thread_id
    # Delete-at-press (owner revision 2026-07-18): the screen goes NOW,
    # including the topic's tracked evidence-album ids (f8b §4.9).
    await _delete_dialog_screen(
        bot,
        proposals,
        cfg.group_id,
        data,
        thread_id=thread_id,
        pressed_msg_id=cb.message.message_id,
        proposal_msg_id=None,
    )
    key = TopicKey(chat_id=chat_id, thread_id=thread_id)

    async def _cancel_body() -> None:
        if await state.get_state() != BrainDialogSG.in_dialog.state:
            logger.info(
                "lab_confirm_already_committed",
                lab_id=cfg.lab_id,
                manager_id=presser_id,
            )
            return
        await _write_cancel_fate(
            proposals,
            data,
            chat_id=chat_id,
            thread_id=thread_id,
            actor_id=presser_id,
        )
        send_id = data.get("send_id")
        await state.clear()
        await leave_claude_surface(
            (-cfg.lab_id if send_id is None else int(send_id)),
            (manager,),
            operator_id=int(data.get("initiator_id") or presser_id),
        )
        logger.info(
            "lab_dialog_cancelled",
            lab_id=cfg.lab_id,
            send_id=send_id,
            flow_run_id=str(data.get("flow_run_id", "")),
        )

    conductor.run_exclusive(key, _cancel_body)


async def _run_lab_confirm(
    cb: CallbackQuery,
    state: FSMContext,
    registry: dict[int, LabConfig],
    sink: CandidateLabSink,
    manager: LabDialogProcessManager,
    conductor: TopicTurnConductor,
    dishka_container: AsyncContainer,
) -> None:
    """✅ — commit-what-is-on-screen (f7 §4.5): gate the press, then run the
    commit body OFF-handler under the topic lock (run_exclusive awaits an
    in-flight turn)."""
    assert cb.message is not None
    assert cb.bot is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    bot = cb.bot
    data = await state.get_data()
    gate = await _confirm_gate(cb, registry, dishka_container, data)
    if gate is None:
        return
    cfg, thread_id, presser_id, proposals, row = gate
    body = str(data.get("confirm_body") or "")
    if not body.strip():
        # Nothing to commit — the middleware auto-answers silently (f7 locked
        # rule 11: the old hint toast is dead).
        return
    force_uz()
    # Delete-at-press (owner revision 2026-07-18): the confirm screen + every
    # bot draft + tracked evidence-album ids (f8b §4.9) leave the group NOW; the
    # recording runs behind the lock and the operator never learns about it
    # (failures page the error topic).
    deleted = await _delete_dialog_screen(
        bot,
        proposals,
        cfg.group_id,
        data,
        thread_id=thread_id,
        pressed_msg_id=cb.message.message_id,
        proposal_msg_id=row.proposal_msg_id if row is not None else None,
    )
    logger.info("observer_confirmation_deleted", group_id=cfg.group_id, count=deleted)
    key = TopicKey(chat_id=cb.message.chat.id, thread_id=thread_id)

    async def _confirm_body() -> None:
        # Post-work CR: re-check UNDER the lock — a second press queued behind an
        # in-flight commit would re-sink the same message; every finished body
        # (success OR failure) clears the FSM state, so the second body drops.
        if await state.get_state() != BrainDialogSG.in_dialog.state:
            logger.info(
                "lab_confirm_already_committed",
                lab_id=cfg.lab_id,
                manager_id=presser_id,
            )
            return
        committed = await _commit_lab_verdict(
            cb=cb,
            cfg=cfg,
            state=state,
            data=data,
            sink=sink,
            manager=manager,
        )
        if committed and row is not None:
            edited = await write_confirmed_fate(proposals, row, presser_id=presser_id)
            logger.info(
                "observer_proposal_confirmed",
                pid=row.id,
                kind=row.kind.value,
                edited=edited,
                manager_id=presser_id,
            )

    conductor.run_exclusive(key, _confirm_body)


async def _require_lab_operator(
    cb: CallbackQuery, cfg: LabConfig, container: AsyncContainer
) -> bool:
    """f8a §4.1: the three lab buttons are operator-only. A non-operator press is
    refused with the no-access toast + a log, and the press does nothing (the
    owner MESSAGE bypass in the group guard is untouched — only the BUTTONS
    refuse). Returns True when the presser may act."""
    assert cb.from_user is not None
    repo = await container.get(LabPartnersRepository)
    if await repo.is_operator(cb.from_user.id, cfg.lab_id):
        return True
    with contextlib.suppress(TelegramBadRequest):
        await cb.answer(text=TopicGroupTemplates.no_access())
    logger.info(
        "lab_press_refused_not_operator",
        lab_id=cfg.lab_id,
        manager_id=cb.from_user.id,
    )
    return False


async def _confirm_gate(
    cb: CallbackQuery,
    registry: dict[int, LabConfig],
    container: AsyncContainer,
    data: dict[str, Any],
) -> tuple[LabConfig, int, int, ProposalPressSide, ProposalRow | None] | None:
    """The ✅ press gate (f8a §4.1 + §4.4): a live config; operator-only buttons;
    the General thread (F-2A-1: thread_id=None) is a logged drop, not a crash;
    an outdated press (a DIFFERENT proposal is pending than the pressed message)
    strips + toasts «⬇️ Устарело …». Resolves the pending row by the PRESSED
    message first (Amendment 1). Returns (cfg, thread_id, presser_id, proposals,
    row) or None when nothing may commit."""
    assert cb.from_user is not None
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    cfg = _cfg_for_chat(registry, cb.message.chat.id)
    if cfg is None:
        logger.info("lab_confirm_dropped_no_config", chat_id=cb.message.chat.id)
        return None
    presser_id = cb.from_user.id
    thread_id = cb.message.message_thread_id
    chat_id = cb.message.chat.id
    pressed_msg_id = cb.message.message_id
    proposals = await container.get(ProposalPressSide)
    row = await proposals.pending_by_msg_id(chat_id, thread_id, pressed_msg_id)
    fallback = (
        None
        if row is not None
        else await resolve_pending_row(
            proposals, data, chat_id=chat_id, thread_id=thread_id
        )
    )
    # 1. operator-only buttons (bump a wrong press when a row resolves).
    repo = await container.get(LabPartnersRepository)
    if not await repo.is_operator(presser_id, cfg.lab_id):
        bump_row = row or fallback
        if bump_row is not None:
            await proposals.bump_wrong_role(bump_row.id)
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=TopicGroupTemplates.no_access())
        logger.info(
            "lab_press_refused_not_operator", lab_id=cfg.lab_id, manager_id=presser_id
        )
        return None
    # 2. General thread (F-2A-1): thread_id None must NOT crash — logged drop.
    if thread_id is None:
        logger.info(
            "lab_confirm_general_ignored", lab_id=cfg.lab_id, manager_id=presser_id
        )
        return None
    # 3. OUTDATED: a DIFFERENT proposal is pending than the pressed message.
    if row is None and fallback is not None:
        # Every lab group edit rides the GroupSender (drift-lock §5.10).
        sender = await container.get(GroupSender)
        with contextlib.suppress(TelegramBadRequest):
            await sender.edit_message_reply_markup(chat_id, pressed_msg_id, None)
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=ObserverTemplates.outdated_toast())
        logger.info(
            "observer_outdated_press",
            lab_id=cfg.lab_id,
            manager_id=presser_id,
            pid=fallback.id,
            pressed_msg_id=pressed_msg_id,
        )
        return None
    return cfg, thread_id, presser_id, proposals, row


async def _write_cancel_fate(
    proposals: ProposalPressSide,
    data: dict[str, Any],
    *,
    chat_id: int,
    thread_id: int | None,
    actor_id: int,
) -> None:
    """◀ writes the pending row's CANCELLED fate (f7 §4.14); no row → no-op."""
    row = await resolve_pending_row(
        proposals, data, chat_id=chat_id, thread_id=thread_id
    )
    if row is not None:
        await proposals.set_fate(row.id, ProposalFate.CANCELLED, actor_id=actor_id)
        logger.info(
            "observer_proposal_cancelled",
            pid=row.id,
            kind=row.kind.value,
            manager_id=actor_id,
        )


async def _commit_lab_verdict(
    *,
    cb: CallbackQuery,
    cfg: LabConfig,
    state: FSMContext,
    data: dict[str, Any],
    sink: CandidateLabSink,
    manager: LabDialogProcessManager,
) -> bool:
    """C-Exec-6 pure-code commit (owner revision 2026-07-18): SINK FIRST — the
    sink event lights the manager's badge; the operator's own words already
    stand in the topic and the confirm screen was deleted AT the press. A sink
    failure pages the error topic and CLOSES the dialog (the screen is gone —
    recovery is a manual owner operation). Returns True when the sink landed
    (the caller then writes the fate)."""
    assert cb.from_user is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)
    body = str(data.get("confirm_body") or "")
    text_ru = ""
    with contextlib.suppress(ValueError, TypeError):
        facts = json.loads(str(data.get("confirm_facts") or "{}"))
        if isinstance(facts, dict):
            text_ru = str(facts.get("text_ru", "") or "")
    send_id = data.get("send_id")
    contact_id = data.get("contact_id")
    flow_run_id = str(data.get("flow_run_id", ""))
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
            # The manager's badge did NOT light — page the topic (logging.md
            # §5); the pending row stays in the DB for the manual replay.
            logger.exception(
                "lab_dialog_sink_failed",
                flow_run_id=flow_run_id,
                lab_id=cfg.lab_id,
                send_id=send_id,
            )
            await state.clear()
            await leave_claude_surface(
                (-cfg.lab_id if send_id is None else int(send_id)),
                (manager,),
                operator_id=int(data.get("initiator_id") or cb.from_user.id),
            )
            return False
    logger.info(
        "lab_dialog_confirmed",
        flow_run_id=flow_run_id,
        lab_id=cfg.lab_id,
        send_id=send_id,
    )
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
    return True
