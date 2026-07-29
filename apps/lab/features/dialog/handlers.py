"""Lab Q&A composer — the lab-side `brain_dialog` adapter (1d Task 15; ф5а T10).

An operator's TEXT message in a live girl-topic (or the general «Анализы» thread)
enters the dialog — the message IS the entry, no screen. Handlers are ENQUEUE-ONLY
(§4.18-A6): the text handler resolves whether to accept the line, retires live
keyboards (A4), and submits it to the per-topic conductor; the batch runner
(`runner.py`) composes the prompt and drives the engine. On ✅ the commit is PURE
CODE (C-Exec-6 — this surface has no MCP tools), run OFF-handler under the topic
lock: post the body into the topic, write the sink event (girl topics only — the
general topic is DELIVER-ONLY, C26), strip the pressed keyboard (F2-53 §8 —
nothing is ever deleted, the dialog stays on screen).

Dialog keys (C4): girl topic → `send_id`; general topic → `-lab_id`.
Media in topics keep the intake path (C-Exec-7 — board router wins first).
"""

from __future__ import annotations

import contextlib
import json
from dataclasses import dataclass
from typing import Any, assert_never

import structlog
from aiogram import Bot, F, Router, flags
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

from apps.lab.config import LabConfig
from apps.lab.features.board.render import force_uz
from apps.lab.features.dialog.runner import _cfg_for_chat
from apps.lab.providers.confirm_deps import LabConfirmDeps
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent
from libs.doctor_link import DoctorDispatcher
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.delivered_refs import (
    DeliveredKind,
    DeliveredRef,
    DeliveredRefsRepo,
    record_delivered_ref,
)
from libs.flows.observer_proposals import (
    KEYBOARD_KINDS,
    ObserverProposalKind,
    PendingGlanceFile,
    ProposalPressSide,
    ProposalRow,
    RelayOutPayload,
    parse_payload,
    resolve_pending_row,
    write_confirmed_fate,
)
from libs.flows.press_toast import answer_once, flash_press_toast
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.lab_link import CandidateLabSink, RelayOrigin
from libs.llm.capture.model import DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.models.enums import SpeakerRole, Surface
from libs.telegram.direct_address import is_direct_address
from libs.telegram.dm_files import send_named_dm
from libs.telegram.group_sender import GroupSender
from libs.telegram.speech import compose_relayed_speech
from libs.templates.observer import ObserverTemplates
from libs.templates.topic_group import TopicGroupTemplates
from libs.topics.topic_service import GENERAL_THREAD_ID

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class _ManagerTarget:
    """A resolved lab General relay to a manager DM (f8c row 29)."""

    manager_id: int


@dataclass(frozen=True, slots=True)
class _DoctorTarget:
    """A resolved lab General relay back to a doctor (f8c R4) — carries the
    delivered question's parsed `RelayOrigin` (malformed blobs are refused at
    the press gate by `_origin_of`, never mid-delivery)."""

    origin: RelayOrigin


@dataclass(frozen=True, slots=True)
class _RelayPress:
    """The gate's resolved General-relay press subject — the config, the fate
    repo and the pressed row travel together through the press + delivery seams
    (fix-2: keeps both under the handlers.md §2 arg cap without a `noqa`)."""

    cfg: LabConfig
    proposals: ProposalPressSide
    row: ProposalRow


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
    # The lab group renders in Uzbek for everyone — hoisted above the gate so
    # every string this press shows an OPERATOR is Uzbek, refusals included
    # (they leaked RU before fix-2, because force_uz sat below their return).
    force_uz()
    data = await state.get_data()
    gate = await _confirm_gate(
        cb, callback_answer, deps.registry, dishka_container, data
    )
    if gate is None:
        return
    cfg, thread_id, presser_id, proposals, row = gate
    if thread_id is None:
        # f8c row 29: the General relay commit path (resolution → refusal or
        # delivery) — a distinct shape from the girl-topic verdict below.
        assert row is not None  # the gate guaranteed a RELAY_OUT row for General
        await _run_general_relay(
            cb,
            state,
            callback_answer,
            _RelayPress(cfg=cfg, proposals=proposals, row=row),
            deps,
            dishka_container,
        )
        return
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
    if await _strip_confirm_keyboard(
        deps.sender, cfg.group_id, cb.message.message_id
    ):
        logger.info("observer_confirm_keyboard_stripped", group_id=cfg.group_id)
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
                deps.sender, cfg.group_id, cb.message.message_id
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


async def _resolve_relay_target(
    payload: RelayOutPayload,
    data: dict[str, Any],
    delivered: DeliveredRefsRepo,
    chat_id: int,
) -> _ManagerTarget | _DoctorTarget | None:
    """f8c row 29 recipient resolution. manager → the reply-target `manager_msg`
    sender, else the thread's newest asking-manager; doctor → the reply-target
    ref `origin`, else the thread's newest origin-carrying ref. `lab` (defensive)
    and any unresolvable case → None (the press gate refuses politely)."""
    reply_target = data.get("reply_target")
    reply_ref: DeliveredRef | None = None
    if reply_target is not None:
        refs = await delivered.get_many(chat_id, [int(reply_target)])
        reply_ref = refs.get(int(reply_target))
    match payload.recipient:
        case "manager":
            if (
                reply_ref is not None
                and reply_ref.kind is DeliveredKind.MANAGER_MSG
                and reply_ref.ref.get("sender_id") is not None
            ):
                return _ManagerTarget(manager_id=int(reply_ref.ref["sender_id"]))
            recent = await delivered.recent_manager_senders(chat_id, None, limit=1)
            return _ManagerTarget(manager_id=recent[0]) if recent else None
        case "doctor":
            origin = _origin_of(reply_ref)
            if origin is None:
                origin = _origin_of(await delivered.latest_with_origin(chat_id, None))
            return _DoctorTarget(origin=origin) if origin is not None else None
        case "lab":
            return None  # defensive — a lab-addressed relay has no target here
        case _:
            assert_never(payload.recipient)


def _origin_of(ref: DeliveredRef | None) -> RelayOrigin | None:
    """The parsed R4 origin on a `manager_msg` ref, or None (absent/malformed)."""
    if ref is None or ref.kind is not DeliveredKind.MANAGER_MSG:
        return None
    return RelayOrigin.parse(ref.ref.get("origin"))


async def _run_general_relay(
    cb: CallbackQuery,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    press: _RelayPress,
    deps: LabConfirmDeps,
    container: AsyncContainer,
) -> None:
    """f8c row 29 press side: resolve the recipient, refuse politely if it cannot
    be resolved (screen + row survive), else strip-at-press and deliver under the
    topic lock."""
    assert cb.bot is not None
    assert cb.message is not None
    assert cb.from_user is not None
    assert not isinstance(cb.message, InaccessibleMessage)  # handlers.md §17
    cfg, row = press.cfg, press.row
    bot = cb.bot
    presser_id = cb.from_user.id
    data = await state.get_data()
    chat_id = cb.message.chat.id
    payload = parse_payload(row.kind, row.payload)
    if not isinstance(payload, RelayOutPayload):
        logger.info("lab_general_relay_not_a_relay", pid=row.id)  # silent no-commit
        return
    delivered = await container.get(DeliveredRefsRepo)
    target = await _resolve_relay_target(payload, data, delivered, chat_id)
    if target is None:
        await answer_once(cb, callback_answer, ObserverTemplates.relay_no_recipient())
        logger.info(
            "observer_relay_no_recipient",
            pid=row.id,
            recipient=payload.recipient,
            manager_id=presser_id,
        )
        return  # the screen + row survive — the operator names the addressee
    # Resolved: the press commits, so it answers with the brain's toast.
    await flash_press_toast(cb, callback_answer, data)
    # F2-53 §8: an unresolvable recipient already refused above (keyboard intact
    # for the retry); a resolved one STRIPS the pressed keyboard through the
    # flood-aware gateway (the lab hard-enforces F2-21), never deletes.
    if await _strip_confirm_keyboard(
        deps.sender, cfg.group_id, cb.message.message_id
    ):
        logger.info("observer_confirm_keyboard_stripped", group_id=cfg.group_id)
    key = TopicKey(chat_id=chat_id, thread_id=None)

    async def _relay_body() -> None:
        if await state.get_state() != BrainDialogSG.in_dialog.state:
            logger.info("lab_general_relay_already_committed", pid=row.id)
            return
        try:
            await _general_relay_body(
                press, bot, presser_id, payload, target, container, deps.sender
            )
        except Exception:
            # the screen was stripped at the press — a delivery failure pages the
            # error topic and is recovered by a manual owner op (no retry UX).
            logger.exception(
                "lab_general_relay_failed", pid=row.id, recipient=payload.recipient
            )
        finally:
            for entry in data.get("pending_files", []):
                parsed = PendingGlanceFile.parse(entry)
                logger.info(
                    "lab_glance_evaluated",
                    category=parsed.category if parsed else None,
                    outcome="confirmed",
                )
            await state.update_data(pending_files=[])
            await state.clear()
            await leave_claude_surface(
                -cfg.lab_id,
                (deps.manager,),
                operator_id=int(data.get("initiator_id") or presser_id),
            )

    deps.conductor.run_exclusive(key, _relay_body)


async def _general_relay_body(
    press: _RelayPress,
    bot: Bot,
    presser_id: int,
    payload: RelayOutPayload,
    target: _ManagerTarget | _DoctorTarget,
    container: AsyncContainer,
    sender: GroupSender,
) -> None:
    """Deliver the resolved lab General relay + write the bookkeeping (relay stamp,
    LAB_ANSWER refs, the doctor's open-question close, confirmed fate)."""
    cfg, proposals, row = press.cfg, press.proposals, press.row
    text_ru = payload.text_ru or payload.text
    files = list(zip(payload.file_ids, payload.file_kinds, strict=False))
    delivered = await container.get(DeliveredRefsRepo)
    # F2-45: the lab speaks with 🔬 + its own name (operators have no name column
    # — migration 019 keys `lab_partner_operators` by (lab_id, telegram_id)).
    body = compose_relayed_speech(SpeakerRole.LAB_OPERATOR, cfg.name, text_ru)
    answer_chat: int | None = None
    answer_thread: int | None = None
    origin_pid: int | None = None
    if isinstance(target, _ManagerTarget):
        sent_ids = await send_named_dm(bot, target.manager_id, body, files)
        answer_chat = target.manager_id  # the DM chat the answer lives in
    elif target.origin.contact_id is not None and target.origin.duty is not None:
        # girl-bound doctor delivery — the dispatcher owns the doctor group's refs.
        dispatcher = await container.get(DoctorDispatcher)
        mid = await dispatcher.deliver_manager_message(
            contact_id=target.origin.contact_id,
            duty=target.origin.duty,
            text_ru=text_ru,
            sender_name=cfg.name,
            files=files,
            sender_id=presser_id,
            sender_role=SpeakerRole.LAB_OPERATOR,
        )
        sent_ids = [mid]
        origin_pid = target.origin.pid
    else:
        # girl-less doctor delivery (R4 legal target): the doctor group's General.
        # RelayOrigin.parse guarantees doctor_group_id on the non-girl-bound branch.
        assert target.origin.doctor_group_id is not None
        gid = target.origin.doctor_group_id
        msg = await sender.send_message(
            gid, message_thread_id=GENERAL_THREAD_ID, text=body, parse_mode="HTML"
        )
        sent_ids = [msg.message_id]
        for file_id, kind in files:
            if kind == "photo":
                fmsg = await sender.send_photo(
                    gid, file_id, message_thread_id=GENERAL_THREAD_ID
                )
            else:
                fmsg = await sender.send_document(
                    gid, file_id, message_thread_id=GENERAL_THREAD_ID
                )
            sent_ids.append(fmsg.message_id)
        answer_chat, answer_thread = gid, GENERAL_THREAD_ID
        origin_pid = target.origin.pid
    await proposals.record_relay_sent(
        row.id,
        {
            "recipient": payload.recipient,
            "sent_msg_ids": sent_ids,
            "sent_at": now_tashkent().isoformat(),
        },
    )
    if answer_chat is not None:
        for mid in sent_ids:
            await record_delivered_ref(
                delivered,
                chat_id=answer_chat,
                message_id=mid,
                thread_id=answer_thread,
                kind=DeliveredKind.LAB_ANSWER,
                ref={"event_id": None, "pid": row.id},
            )
    if origin_pid is not None:
        await proposals.record_relay_answered(int(origin_pid), sent_ids[0])
    edited = await write_confirmed_fate(proposals, row, presser_id=presser_id)
    # Re-assert the strip after the fate write (the T2 press-vs-turn race —
    # see _run_lab_confirm's twin comment); idempotent.
    if row.proposal_msg_id is not None:
        await _strip_confirm_keyboard(sender, cfg.group_id, row.proposal_msg_id)
    logger.info(
        "lab_general_relay_delivered",
        pid=row.id,
        recipient=payload.recipient,
        sent=len(sent_ids),
        edited=edited,
    )


async def _require_lab_operator(
    cb: CallbackQuery, cfg: LabConfig, container: AsyncContainer
) -> bool:
    """f8a §4.1: the lab confirm button (✅ — the only one left after F2-53 §5)
    is operator-only. A non-operator press is refused with the no-access toast +
    a log, and the press does nothing (the owner MESSAGE bypass in the group
    guard is untouched — only the BUTTON refuses). Returns True when the presser
    may act."""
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
    callback_answer: CallbackAnswer,
    registry: dict[int, LabConfig],
    container: AsyncContainer,
    data: dict[str, Any],
) -> tuple[LabConfig, int | None, int, ProposalPressSide, ProposalRow | None] | None:
    """The ✅ press gate (f8a §4.1 + §4.4): a live config; operator-only buttons;
    the General thread (F-2A-1: thread_id=None) commits a resolvable RELAY_OUT
    row (f8c row 29); anything else there is a logged drop, not a crash;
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
        await answer_once(cb, callback_answer, TopicGroupTemplates.no_access())
        logger.info(
            "lab_press_refused_not_operator", lab_id=cfg.lab_id, manager_id=presser_id
        )
        return None
    # 2. General thread (F-2A-1, thread_id None): a resolvable RELAY_OUT row is a
    # relay commit (f8c row 29 — allowed); anything else is the logged drop.
    if thread_id is None:
        relay_row = row or fallback
        if relay_row is None or relay_row.kind is not ObserverProposalKind.RELAY_OUT:
            logger.info(
                "lab_confirm_general_ignored", lab_id=cfg.lab_id, manager_id=presser_id
            )
            return None
        return cfg, thread_id, presser_id, proposals, relay_row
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
        await _strip_confirm_keyboard(sender, cfg.group_id, pressed_msg_id)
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
