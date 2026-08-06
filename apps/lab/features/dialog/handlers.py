"""Lab Q&A composer — the lab-side `brain_dialog` adapter (1d Task 15; ф5а T10).

An operator's TEXT message in a live girl-topic
enters the dialog — the message IS the entry, no screen. Handlers are ENQUEUE-ONLY
(§4.18-A6): the text handler resolves whether to accept the line, retires live
keyboards (A4), and submits it to the per-topic conductor; the batch runner
(`runner.py`) composes the prompt and drives the engine. On ✅ the commit is PURE
CODE (C-Exec-6 — this surface has no MCP tools), run OFF-handler under the topic
lock: post the body into the topic, write the sink event, strip the pressed
keyboard (F2-53 §8 — nothing is ever deleted, the dialog stays on screen).

Dialog key (C4): the girl topic → `send_id`. The general key `-lab_id` died
with the General questions (fix-3 §4.19).
Media in topics keep the intake path (C-Exec-7 — board router wins first).
"""

from __future__ import annotations

import contextlib
import json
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

from apps.lab.config import LabConfig, lab_for_chat
from apps.lab.features.board.render import OPERATOR_ROOM_LANGUAGE, force_lang
from apps.lab.providers.confirm_deps import LabConfirmDeps
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.observer_proposals import (
    KEYBOARD_KINDS,
    ProposalPressSide,
    ProposalRow,
    resolve_pending_row,
    write_confirmed_fate,
)
from libs.flows.press_toast import answer_once, flash_press_toast
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.lab_link import CandidateLabSink
from libs.llm.capture.model import DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.models.enums import Surface
from libs.rooms.models import RoomLanguage
from libs.telegram.direct_address import is_direct_address
from libs.telegram.group_sender import GroupSender
from libs.templates.observer import ObserverTemplates
from libs.templates.topic_group import TopicGroupTemplates
from libs.topics.topic_service import GENERAL_THREAD_ID

logger = structlog.get_logger(__name__)


def _press_room_language(
    registry: dict[int, LabConfig], cb: CallbackQuery
) -> RoomLanguage:
    """The language of the room this press came from (T28)."""
    chat_id = cb.message.chat.id if cb.message else 0
    cfg = lab_for_chat(registry, chat_id)
    if cfg is None:
        return OPERATOR_ROOM_LANGUAGE
    room = cfg.room_for_chat(chat_id)
    return room.language if room is not None else cfg.primary_room.language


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
        await submit_lab_dialog_line(msg, state, registry, repo, conductor, sender)

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_lab_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        confirm_deps: FromDishka[LabConfirmDeps],
        dishka_container: AsyncContainer,
    ) -> None:
        await _run_lab_confirm(
            cb, state, callback_answer, confirm_deps, dishka_container
        )

    return router


async def submit_lab_dialog_line(
    msg: Message,
    state: FSMContext,
    registry: dict[int, LabConfig],
    repo: LabRepository,
    conductor: TopicTurnConductor,
    sender: GroupSender,
) -> None:
    """Decide whether one line is Claude's to answer, and enqueue it if so.

    Enqueue-only (§4.18-A6): the cfg + girl-topic accept check decides only
    whether to TAKE the line; the send snapshot for composition is the runner's.
    A module-level function so the decision can be exercised without a container
    — the handler above is one line of delegation."""
    assert msg.from_user is not None
    assert msg.bot is not None
    cfg = lab_for_chat(registry, msg.chat.id)
    if cfg is None:
        return
    thread_id = msg.message_thread_id
    # fix-3 §4.19 (item t): only a GIRL's topic feeds the dialog — General
    # is board-only and its messages are deleted by the guard before they
    # reach here (this is the belt, not the braces). F-2A-1: real General
    # messages arrive with message_thread_id=None.
    if thread_id is None or thread_id == GENERAL_THREAD_ID:
        return
    send = await repo.by_thread(thread_id)
    if send is None:
        # A girl topic with no live send is plain group chatter.
        return
    # lab-one §4.1: the lab writing in her topic is the room being alive —
    # it resets the 5h quiet clock the sweep computes. The send is already
    # fetched above; no second query.
    await repo.touch_activity(send.id)
    # T40: her topic is a room where people TALK TO EACH OTHER now, not a
    # console. A line only wakes Claude when it is ADDRESSED to him — a reply
    # to something HE said, or his @username / name in the text. That is
    # exactly `is_direct_address`, the predicate the doctor surface already
    # uses for its own flush, so the two surfaces cannot drift apart on what
    # «addressed» means.
    #
    # A line that does not enter is NOT lost: the mirror runs first and never
    # consumes, so it has already reached the other room. What changed is only
    # that two people arranging a courier no longer wake the brain twice.
    addressed = await is_direct_address(msg)
    if not addressed:
        logger.info(
            "lab_dialog_line_not_addressed",
            send_id=send.id,
            thread_id=thread_id,
            message_id=msg.message_id,
        )
        return
    force_lang(cfg.primary_room.language)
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
        # Every line that gets this far is addressed to him, so every one of
        # them flushes the batch — the debounce exists for the lines this
        # handler now drops before they are ever queued.
        urgent=True,
    )


async def _run_lab_confirm(
    cb: CallbackQuery,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    deps: LabConfirmDeps,
    dishka_container: AsyncContainer,
) -> None:
    """✅ — commit-what-is-on-screen (f7 §4.5): gate the press, then run the
    commit body OFF-handler under the topic lock (run_exclusive awaits an
    in-flight turn).

    fix-2 ledger 7: every press ANSWERS. A refusal answers with its own words
    inside the gate; a commit answers with the brain's `[[TOAST:]]` here. The
    handler runs under `@flags.callback_answer(pre=False)`, so this is the
    query's FIRST answer — under the global `pre=True` it was the second, which
    is why the operator saw nothing at all."""
    assert cb.message is not None
    assert cb.bot is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    # T28: the room the press came from decides — hoisted above the gate so
    # every string this press shows is in that room's language, refusals
    # included (they leaked RU before fix-2, because the pin sat below their
    # return).
    force_lang(_press_room_language(deps.registry, cb))
    data = await state.get_data()
    gate = await _confirm_gate(
        cb, callback_answer, deps.registry, dishka_container, data
    )
    if gate is None:
        return
    cfg, thread_id, presser_id, proposals, row = gate
    # The toast fires NOW, before the commit body leaves for the topic lock —
    # the outcome lands a model-turn later, past Telegram's answer window.
    await flash_press_toast(cb, callback_answer, data)
    body = str(data.get("confirm_body") or "")
    if not body.strip():
        # Nothing to commit — the press toast already fired above.
        return
    # F2-53 §8: bot messages in groups are NEVER deleted — STRIP the pressed
    # confirm's keyboard through the flood-aware gateway instead; the dialog
    # stays on screen. The recording runs behind the lock and the operator never
    # learns about it (failures page the error topic).
    group_id = cfg.primary_room.group_id
    if await _strip_confirm_keyboard(deps.sender, group_id, cb.message.message_id):
        logger.info("observer_confirm_keyboard_stripped", group_id=group_id)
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
            sink=deps.sink,
            manager=deps.manager,
            repo=deps.repo,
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
            # A batch turn in flight AT the press may have RESTORED the pressed
            # keyboard before this body acquired the topic lock. Re-assert the
            # strip now that the fate is written — idempotent; no later restore
            # touches a fated row (post-work 2026-07-25).
            assert cb.message is not None
            await _strip_confirm_keyboard(
                deps.sender, cfg.primary_room.group_id, cb.message.message_id
            )

    deps.conductor.run_exclusive(key, _confirm_body)


async def _strip_confirm_keyboard(
    sender: GroupSender, group_id: int, message_id: int
) -> bool:
    """F2-53 §8: bot messages in groups are NEVER deleted — strip the pressed
    confirm's keyboard through the flood-aware gateway (the lab hard-enforces
    F2-21). Returns True when the edit landed; a TelegramBadRequest (already
    stripped / message gone) logs the noop and returns False — never claim a
    strip that did not happen (post-work 2026-07-25)."""
    try:
        await sender.edit_message_reply_markup(group_id, message_id, None)
    except TelegramBadRequest as exc:
        logger.debug(
            "observer_confirm_strip_noop",
            group_id=group_id,
            message_id=message_id,
            error=str(exc),
        )
        return False
    return True


async def _confirm_gate(
    cb: CallbackQuery,
    callback_answer: CallbackAnswer,
    registry: dict[int, LabConfig],
    container: AsyncContainer,
    data: dict[str, Any],
) -> tuple[LabConfig, int | None, int, ProposalPressSide, ProposalRow | None] | None:
    """The ✅ press gate (f8a §4.1 + §4.4): a live config; operator-only buttons;
    a General-thread press (thread_id=None) is a logged drop — fix-3 §4.19 made
    General board-only, so nothing is pressable there any more;
    an outdated press (a DIFFERENT proposal is pending than the pressed message)
    strips + toasts «⬇️ Устарело …». Resolves the pending row by the PRESSED
    message first (Amendment 1). Returns (cfg, thread_id, presser_id, proposals,
    row) or None when nothing may commit."""
    assert cb.from_user is not None
    assert cb.bot is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    cfg = lab_for_chat(registry, cb.message.chat.id)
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
        await answer_once(cb, callback_answer, TopicGroupTemplates.no_access())
        logger.info(
            "lab_press_refused_not_operator", lab_id=cfg.lab_id, manager_id=presser_id
        )
        return None
    # 2. General thread (F-2A-1, thread_id None): nothing is pressable there
    # any more — fix-3 §4.19 made General board-only, so the relay commit path
    # died with the questions that used to arrive on it.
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
        await answer_once(cb, callback_answer, ObserverTemplates.outdated_toast())
        logger.info(
            "observer_outdated_press",
            lab_id=cfg.lab_id,
            manager_id=presser_id,
            pid=fallback.id,
            pressed_msg_id=pressed_msg_id,
        )
        return None
    if row is not None and row.kind not in KEYBOARD_KINDS:
        # A press on a BUTTONLESS kind (a CLARIFY question) — stale UI from the
        # pre-fix restore bug (post-work 2026-07-25): such a row never carried a
        # confirm; strip the bogus keyboard and drop the press.
        sender = await container.get(GroupSender)
        await _strip_confirm_keyboard(sender, cfg.primary_room.group_id, pressed_msg_id)
        logger.info(
            "observer_confirm_stale_row",
            lab_id=cfg.lab_id,
            manager_id=presser_id,
            kind=row.kind.value,
        )
        return None
    return cfg, thread_id, presser_id, proposals, row


async def _commit_lab_verdict(
    *,
    cb: CallbackQuery,
    cfg: LabConfig,
    state: FSMContext,
    data: dict[str, Any],
    sink: CandidateLabSink,
    manager: LabDialogProcessManager,
    repo: LabRepository,
) -> bool:
    """C-Exec-6 pure-code commit (owner revision 2026-07-18): SINK FIRST — the
    sink event lights the manager's badge; the operator's own words already
    stand in the topic and the confirm screen's keyboard was already stripped
    at the press (F2-53 §8 — the screen itself stays). A sink
    failure pages the error topic and CLOSES the dialog (the screen's button is
    already gone — recovery is a manual owner operation). Returns True when the
    sink landed (the caller then writes the fate)."""
    assert cb.from_user is not None
    assert cb.message is not None
    assert not isinstance(cb.message, InaccessibleMessage)
    body = str(data.get("confirm_body") or "")
    text_ru = ""
    with contextlib.suppress(ValueError, TypeError):
        facts = json.loads(str(data.get("confirm_facts") or "{}"))
        if isinstance(facts, dict):
            text_ru = str(facts.get("text_ru", "") or "")
    # fix-3 §4.19: every lab dialog now belongs to a girl's topic, so the FSM
    # always carries her send — the surface key is that send id.
    send_id = int(data["send_id"])
    # lab-one §4.1: the ✅ commit is the lab acting in her room — it resets the
    # 5h quiet clock the sweep computes.
    await repo.touch_activity(send_id)
    contact_id = data.get("contact_id")
    flow_run_id = str(data.get("flow_run_id", ""))
    if contact_id is not None and send_id is not None:
        try:
            await sink.lab_message(
                contact_id=int(contact_id),
                send_id=send_id,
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
                send_id,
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
        send_id,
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
