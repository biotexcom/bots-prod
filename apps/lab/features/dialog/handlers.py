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
from apps.lab.features.dialog.templates import LabDialogTemplates
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.observer_proposals import (
    ObserverProposalsRepo,
    ProposalFate,
    ProposalRow,
    resolve_pending_row,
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
from libs.templates.claude_banners import ClaudeBannerTemplates
from libs.templates.observer import ObserverTemplates
from libs.templates.topic_group import TopicGroupTemplates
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
        dishka_container: AsyncContainer,
    ) -> None:
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
        assert cb.from_user is not None
        cfg = _cfg_for_chat(registry, cb.message.chat.id)
        if cfg is None:
            logger.info("lab_cancel_dropped_no_config", chat_id=cb.message.chat.id)
            return
        # ◀ operator-only (f8a §4.1): a non-operator's cancel is refused BEFORE
        # any fate write / draft delete.
        if not await _require_lab_operator(cb, cfg, dishka_container):
            return
        data = await state.get_data()
        await _write_cancel_fate(
            await dishka_container.get(ObserverProposalsRepo),
            data,
            chat_id=cb.message.chat.id,
            thread_id=cb.message.message_thread_id,
            actor_id=cb.from_user.id,
        )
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
    key = TopicKey(chat_id=cb.message.chat.id, thread_id=thread_id)

    async def _confirm_body() -> None:
        # Post-work CR: re-check UNDER the lock — a second press queued behind an
        # in-flight commit would re-post the same message; the first commit
        # clears the FSM state at its end, so the second body drops here (a
        # FAILED commit keeps the state → retry still works).
        if await state.get_state() != BrainDialogSG.in_dialog.state:
            logger.info(
                "lab_confirm_already_committed",
                lab_id=cfg.lab_id,
                manager_id=presser_id,
            )
            return
        # Capture the drafts (confirm screen + bot replies) BEFORE the commit
        # clears the FSM (f8a §4.3).
        draft_ids = [int(i) for i in data.get("dialog_msg_ids", [])]
        committed = await _commit_lab_verdict(
            cb=cb,
            cfg=cfg,
            state=state,
            data=data,
            sink=sink,
            manager=manager,
            proposals=proposals,
            row=row,
        )
        if committed:
            await _write_fate_and_delete(
                proposals,
                row,
                bot=bot,
                group_id=cfg.group_id,
                draft_ids=draft_ids,
                presser_id=presser_id,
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
) -> tuple[LabConfig, int, int, ObserverProposalsRepo, ProposalRow | None] | None:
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
    proposals = await container.get(ObserverProposalsRepo)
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
    proposals: ObserverProposalsRepo,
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


async def _write_fate_and_delete(
    proposals: ObserverProposalsRepo,
    row: ProposalRow | None,
    *,
    bot: Bot,
    group_id: int,
    draft_ids: list[int],
    presser_id: int,
) -> None:
    """f8a §4.3 (clarify #6): the row's CONFIRMED / EDITED_CONFIRMED fate
    (skipped when nothing is pending — a stale keyboard press), then DELETE the
    confirm screen + every earlier bot reply (`draft_ids`). The operator's own
    words remain (they are human messages, never in `draft_ids`); the manager's
    badge already lit via the sink event. Sent-stamps retired."""
    if row is not None:
        first = await proposals.chain_first_payload(row.id)
        if first == row.payload:
            await proposals.set_fate(
                row.id, ProposalFate.CONFIRMED, actor_id=presser_id
            )
        else:
            await proposals.set_fate(
                row.id,
                ProposalFate.EDITED_CONFIRMED,
                actor_id=presser_id,
                edit_diff={"first": first, "final": row.payload},
            )
        logger.info(
            "observer_proposal_confirmed",
            pid=row.id,
            kind=row.kind.value,
            edited=first != row.payload,
            manager_id=presser_id,
        )
    await delete_messages_chunked(bot, group_id, draft_ids)
    logger.info(
        "observer_confirmation_deleted", group_id=group_id, count=len(draft_ids)
    )


async def _commit_lab_verdict(
    *,
    cb: CallbackQuery,
    cfg: LabConfig,
    state: FSMContext,
    data: dict[str, Any],
    sink: CandidateLabSink,
    manager: LabDialogProcessManager,
    proposals: ObserverProposalsRepo,
    row: ProposalRow | None,
) -> bool:
    """C-Exec-6 pure-code commit (f8a §4.3, clarify #6): SINK FIRST — the sink
    event lights the manager's badge; the operator's own words already stand in
    the topic, so NO final message is reposted (a paced group send is saved and
    the visible outcome is identical to post-then-delete). A sink failure keeps
    the dialog open for the retry press (nothing visible changed). Returns True
    when the sink landed (the caller then writes the fate + deletes the drafts)."""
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
        except Exception as exc:
            # The manager's badge did NOT light — keep the dialog open so ✅ can
            # be retried; nothing visible changed. Page the topic (logging.md §5).
            logger.exception(
                "lab_dialog_sink_failed",
                flow_run_id=flow_run_id,
                lab_id=cfg.lab_id,
                send_id=send_id,
            )
            # f8a §4.5: stash the failure category on the pending row (if any).
            if row is not None:
                category = ClaudeBannerTemplates.classify_error(str(exc)).category
                with contextlib.suppress(Exception):
                    await proposals.set_press_error(row.id, category)
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(
                    text=LabDialogTemplates.commit_failed(), show_alert=True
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
