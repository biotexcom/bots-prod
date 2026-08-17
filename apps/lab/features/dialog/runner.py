"""The lab batch runner (ф5а §4.6) — the conductor's per-topic turn producer.

Mirrors the doctor runner (§4.5) in the lab flavour: a burst of operator lines in
one girl-topic (or the girl-less General questions thread) becomes ONE composer
turn on the full picture. The lab has NO speaker attribution (A1 is doctor-side)
and NO MCP tools — the INPUT block is the newline-joined RAW lines; the commit is
pure code, driven from the confirm handler. f7: girl-topic turns also carry the
observer machinery — the first turn rides the observer STATE lines and every
posted reply passes the `on_reply_posted` fate hook (General stays hook-free,
C26 deliver-only).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import structlog
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from dishka import AsyncContainer
from pydantic import ValidationError

from apps.lab.config import LabConfig, lab_and_room_for_chat
from apps.lab.features.board.intake_batch import resubmit_disarmed
from apps.lab.features.board.render import force_lang
from apps.lab.models.snapshot import LabSnapshot
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.expected_line import expected_line_for_snapshot
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.core.timezone import now_tashkent
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    ObserverSeam,
    run_topic_turn,
)
from libs.flows.delivered_refs import (
    DeliveredRef,
    DeliveredRefsRepo,
    reply_line_suffix,
    resolve_delivered_refs,
)
from libs.flows.fate_seams import FateHookSeams
from libs.flows.observer_proposals import (
    PendingGlanceFile,
    ProposalRaiseSide,
    ProposalStateReader,
    TriggerSpan,
    build_observer_state_lines,
    build_reply_fate_hook,
    build_strip_keyboard_cb,
)
from libs.flows.topic_turns import (
    REBUILD_LINE,
    BatchInfo,
    TopicBatchRunner,
    TopicKey,
    TopicLine,
    TopicTurnQueue,
    TurnOutcome,
)
from libs.lab_link import CandidateLabSink
from libs.llm.capture.model import DialogMeta
from libs.llm.engine.claude_process_manager import MODEL_OPUS
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import Surface
from libs.rooms.mirror import BotText, RoomMirror
from libs.rooms.models import RoomLanguage, RoomRef
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend

logger = structlog.get_logger(__name__)


def _cfg_and_room_for_chat(
    registry: dict[int, LabConfig], chat_id: int
) -> tuple[LabConfig, RoomRef] | None:
    """The lab AND the room a turn arrived in — a lab now has two chats."""
    return lab_and_room_for_chat(registry, chat_id)


def _first_turn_prompt(*, place: str, input_block: str, expected: str = "") -> str:
    head = f"ROLE: lab-dialog\nPLACE: {place}"
    if expected:  # ф6 T14: the ОЖИДАЕТСЯ line rides the first-turn prompt
        head = f"{head}\n{expected}"
    return f"{head}\nINPUT:\n{input_block}"


def _compose_prompt(
    place: str,
    lines: tuple[TopicLine, ...],
    *,
    first_turn: bool,
    rebuild: bool,
    expected: str = "",
    resolved: dict[int, DeliveredRef] | None = None,
) -> str:
    """The batched lab prompt: the RAW lines (no attribution), each with its
    inline reply reference (f8b row 17: a reply onto a bot-delivered file
    resolves to a file reference; otherwise the raw quote). The first turn
    wraps them into ROLE/PLACE/INPUT."""
    resolved = resolved or {}
    block_lines = []
    for line in lines:
        # F2-12/F2-52: every line carries [#id] so the brain can only cite an id
        # its INPUT exposed (a [[REPLY:#id]] anchors to a known message).
        text = f"[#{line.message_id}] {line.text}"
        suffix = reply_line_suffix(
            reply_to_message_id=line.reply_to_message_id,
            reply_quote=line.reply_quote,
            resolved=resolved,
        )
        if suffix:
            text = f"{text} {suffix}"
        block_lines.append(text)
    block = "\n".join(block_lines)
    prompt = (
        _first_turn_prompt(place=place, input_block=block, expected=expected)
        if first_turn
        else f"INPUT:\n{block}"
    )
    return f"{REBUILD_LINE}\n{prompt}" if rebuild else prompt


async def _enter_dialog(
    state: FSMContext, *, cfg: LabConfig, send: LabSend | None, initiator_id: int
) -> dict[str, Any]:
    """Seed the FSM on the first line and log its start. `initiator_id` (the FIRST
    writer) fixes the capture identity for the whole topic-shared dialog."""
    data = await state.get_data()
    if await state.get_state() is not None:
        return data
    flow_run_id = str(uuid4())
    await state.set_state(BrainDialogSG.in_dialog)
    # f8c row 27/29: a glance fork may stash `pending_files` BEFORE the first
    # dialog line (file dropped, then "pass this on") — the fresh seed must not
    # wipe it, or the later RELAY_OUT loses its files (post-work review find).
    prior_stash = data.get("pending_files")
    data = {
        "send_id": send.id if send is not None else None,
        "contact_id": send.contact_id if send is not None else None,
        "first_turn_done": False,
        "flow_run_id": flow_run_id,
        "dialog_msg_ids": [],
        "initiator_id": initiator_id,
    }
    if prior_stash:
        data["pending_files"] = prior_stash
    await state.set_data(data)
    logger.info(
        "lab_dialog_started",
        lab_id=cfg.lab_id,
        send_id=data["send_id"],
        flow_run_id=flow_run_id,
    )
    return data


def _deps(  # noqa: PLR0913 — one seam bundle per engine turn (f7 +2 observer args)
    cfg: LabConfig,
    *,
    room: RoomRef,
    dialog_key: int,
    bot: Bot,
    manager: LabDialogProcessManager,
    state: FSMContext,
    thread_id: int | None,
    data: dict[str, Any],
    group_sender: GroupSender,
    expected: str = "",
    observer_seam: ObserverSeam | None = None,
) -> BrainTurnDeps:
    context: dict[str, Any] = {"send_id": data.get("send_id"), "lab_id": cfg.lab_id}
    if expected:  # ф6 T14: ОЖИДАЕТСЯ into brain_dialogs.context
        context["expected"] = expected
    return BrainTurnDeps(
        bot=bot,
        manager=manager,
        state=state,
        target=DialogTarget(chat_id=room.group_id, thread_id=thread_id),
        dialog_key=dialog_key,
        output_language="uz",
        capture_meta=DialogMeta(
            surface=Surface.LAB_OPERATOR,
            party="lab",
            flow_run_id=str(data["flow_run_id"]),
            initiator_id=int(data["initiator_id"]),
            dialog_key=dialog_key,
            contact_id=int(data["contact_id"]) if data.get("contact_id") else None,
            context=context,
        ),
        observer_seam=observer_seam,
        group_sender=group_sender,
    )


def _accumulate_seen_ids(
    data: dict[str, Any], lines: tuple[TopicLine, ...]
) -> list[int]:
    """F2-12: the lab's known-id set for [[REPLY:#id]] validation — the current
    batch plus every past one, capped at the newest 500 (the doctor speaker_map
    precedent). The lab has no speaker map, so message ids are tracked here."""
    seen = [int(m) for m in data.get("seen_message_ids", [])]
    seen.extend(ln.message_id for ln in lines)
    return seen[-500:]


def _tool_context(
    *,
    bot: Bot,
    container: AsyncContainer,
    telegram_id: int,
    lab_send_id: int | None = None,
    contact_id: int | None = None,
) -> ToolContext:
    return ToolContext(
        telegram_id=telegram_id,
        contact_id=contact_id,
        role=None,  # whitelisted operator — no managers row (1c C3)
        bot=bot,
        container=container.parent_container or container,
        surface=Surface.LAB_OPERATOR,
        # CODE-supplied seam fact for the place hand — the model never names
        # a send itself.
        lab_send_id=lab_send_id,
    )


async def _with_observer_head(
    place: str, proposals: ProposalStateReader, key: TopicKey
) -> str:
    """f7 Clarify 15: append the observer STATE lines to the place head on the
    FIRST turn only (the K-6 staleness contract)."""
    lines = build_observer_state_lines(
        pending=await proposals.pending_for_topic(key.chat_id, key.thread_id),
        open_relays=await proposals.open_relays(key.chat_id, key.thread_id),
        recent=await proposals.recent_confirmed_relays(key.chat_id, key.thread_id),
    )
    if not lines:
        return place
    return place + "\n" + "\n".join(lines)


async def _resolve_lab_replies(
    request: AsyncContainer,
    key: TopicKey,
    lines: tuple[TopicLine, ...],
) -> dict[int, DeliveredRef]:
    """f8b row 17 / C13: reply→file resolution on GIRL topics (fix-3 §4.19
    dropped General lines above this point — they never reach here). One batch
    round-trip when a reply is present."""
    reply_ids = [
        ln.reply_to_message_id for ln in lines if ln.reply_to_message_id is not None
    ]
    if not reply_ids:
        return {}
    delivered = await request.get(DeliveredRefsRepo)
    return await resolve_delivered_refs(delivered, key.chat_id, reply_ids)


async def _lab_expected_line(
    data: dict[str, Any],
    *,
    send: LabSend | None,
    first_turn: bool,
    thread_id: int | None,
) -> str:
    """ф6 T14: the ОЖИДАЕТСЯ line — composed once from the send snapshot (topic
    dialogs only), carried on the FSM afterwards. An enhancement: a malformed
    snapshot degrades to no line (logged at ERROR — a real data defect), never a
    dead turn."""
    if not first_turn:
        return str(data.get("expected_line", ""))
    if send is None:
        return ""
    try:
        return expected_line_for_snapshot(
            LabSnapshot.model_validate(send.snapshot), now=now_tashkent()
        )
    except ValidationError:
        logger.exception(
            "lab_expected_line_skipped", thread_id=thread_id, send_id=send.id
        )
        return ""


async def _answer_into_other_rooms(
    request: AsyncContainer,
    key: TopicKey,
    *,
    send_id: int,
    body: str,
    text_ru: str,
    origin_message_id: int,
) -> None:
    """The operator's answer, said in every OTHER room of this lab.

    NOT translated: the brain already produced both halves — `body` is what it
    posted and `text_ru` is the Russian it put in its own FACTS line — so each
    room re-renders the half it needs, exactly like the bilingual templates and
    unlike a translation, which could drift from what the room actually saw.
    A missing Russian half degrades to the Uzbek text rather than to silence.

    DEGRADE, never fail: the answer already stands in the operator's room.
    """
    if origin_message_id == 0:
        # Nothing was posted (a silent pass) — there is nothing to carry.
        return
    registry = await request.get(dict[int, LabConfig])
    pair = lab_and_room_for_chat(registry, key.chat_id)
    if pair is None:
        return
    cfg, room = pair
    if len(cfg.rooms_in_order) < 2:
        # A lab with one room has nowhere to carry it to.
        return

    async def _render(language: RoomLanguage) -> str:
        if language == "ru" and not text_ru:
            # The accepted degrade must still be VISIBLE (logging.md §5): a
            # developer asked «why did the Russian room get Uzbek text» needs
            # an event to grep, and the brain contract (its FACTS line carries
            # `text_ru` on every relay) says this should never fire.
            logger.error("lab_answer_text_ru_missing", send_id=send_id)
        return text_ru if language == "ru" and text_ru else body

    try:
        mirror = await request.get(RoomMirror)
        await mirror.mirror_bot_post(
            origin=room,
            rooms=cfg.rooms_in_order,
            text=BotText(
                place="girl_topic",
                render=_render,
                send_id=send_id,
                reply_to_message_id=None,
            ),
            origin_message_id=origin_message_id,
        )
    except Exception:
        logger.exception("lab_answer_fanout_failed", send_id=send_id)


async def _lab_observer_seam(
    request: AsyncContainer,
    state: FSMContext,
    key: TopicKey,
    data: dict[str, Any],
    lines: tuple[TopicLine, ...],
    reply_targets: frozenset[int],
) -> ObserverSeam | None:
    """The observer seam (f8b T2): ONE strip callback feeds both the fate
    hook's seams and the engine's observer seam. GIRL topics only — fix-3
    §4.19's early drop means a General line never reaches this builder."""
    strip_cb = build_strip_keyboard_cb(await request.get(GroupSender), key.chat_id)

    async def _pending_files() -> list[PendingGlanceFile]:
        # Re-read at RAISE time (after the turn's updates landed) so a RELAY_OUT
        # carries the glance files (row 27 fork) it answers — f8c row 29. The FSM
        # keeps dump() dicts; malformed/legacy entries parse to None and drop.
        raw = (await state.get_data()).get("pending_files", [])
        return [f for f in map(PendingGlanceFile.parse, raw) if f is not None]

    thread_id = key.thread_id

    async def _answer_posted(
        body: str, facts: dict[str, Any], msg_ids: tuple[int, ...]
    ) -> None:
        """T41: the answer is on screen — light the manager's card badge, and
        (2026-08-07) carry the answer into the lab's OTHER room.

        The sink write is the one the ✅ press used to do. With the press gone,
        POSTED is the moment: the operator's words already stand in the room, so
        the manager learning of them cannot wait for a button nobody presses.

        The fan-out is the other half of the same fact. The engine posts a reply
        into the ONE chat the turn ran in, and the guard drops bot-authored
        messages before the mirror sees them (that is what stops an echo), so
        without this the Russian room saw the manager's question — and never the
        answer to it.

        The seam owns its errors by contract — neither half may un-post the
        reply the room can already read (G4, human first)."""
        contact_id = data.get("contact_id")
        send_id = data.get("send_id")
        if contact_id is None or send_id is None:
            # General chatter, or a topic with no bound send: there is no card
            # to light and no girl to attribute the words to.
            return
        text_ru = str(facts.get("text_ru", "") or "")
        await _answer_into_other_rooms(
            request,
            key,
            send_id=int(send_id),
            body=body,
            text_ru=text_ru,
            origin_message_id=next(iter(msg_ids), 0),
        )
        # The pair `lab_dialog_started` opens (logging.md §13). It used to close
        # at the ✅ press; with the press gone, the answer reaching the room IS
        # the completion — and it is the same moment the manager learns of it.
        logger.info(
            "lab_dialog_completed",
            send_id=send_id,
            contact_id=contact_id,
            flow_run_id=str(data.get("flow_run_id", "")),
        )
        try:
            sink = await request.get(CandidateLabSink)
            await sink.lab_message(
                contact_id=int(contact_id),
                send_id=int(send_id),
                text_uz=body,
                text_ru=text_ru,
                file_ids=[],
                reply_to_message_id=(
                    int(data["reply_target"]) if data.get("reply_target") else None
                ),
                created_by=lines[-1].from_id,
            )
        except Exception:
            logger.exception(
                "lab_dialog_sink_failed",
                send_id=send_id,
                contact_id=contact_id,
            )

    async def _mixup_answer(facts: dict[str, Any]) -> None:
        # lab-dob-cross-check §4.6a. The seam owns its errors (the
        # `strip_keyboard` contract): a failure here must never un-post the
        # reply the room can already read.
        # Narrowing only: the seam is WIRED below solely when this is not None.
        topic_thread = thread_id if thread_id is not None else GENERAL_THREAD_ID
        try:
            intake = await request.get(LabIntakeService)
            send_id = int(data["send_id"])
            outcome = await intake.resolve_mixup_answer(
                send_id=send_id,
                group_id=key.chat_id,
                thread_id=topic_thread,
                facts=facts,
            )
            if outcome.files:
                resubmit_disarmed(
                    intake,
                    send_id=send_id,
                    group_id=key.chat_id,
                    thread_id=topic_thread,
                    operator_id=lines[-1].from_id,
                    files=outcome.files,
                )
        except Exception:
            logger.exception("lab_mixup_answer_failed", send_id=data.get("send_id"))

    fate_hook = build_reply_fate_hook(
        proposals=await request.get(ProposalRaiseSide),
        state=state,
        surface="lab",
        contact_id=int(data["contact_id"]) if data.get("contact_id") else None,
        topic=(key.chat_id, key.thread_id),
        model=MODEL_OPUS,
        trigger_span=TriggerSpan(
            from_message_id=lines[0].message_id,
            to_message_id=lines[-1].message_id,
        ),
        seams=FateHookSeams(
            strip_keyboard=strip_cb,
            pending_files=_pending_files,
            # A General line never reaches this builder, but a girl topic with
            # no bound send (or no thread) has nothing to re-run. The two
            # halves guard different things: `data.get("send_id")` is the
            # crash guard (the hook subscripts `data["send_id"]`), while
            # `thread_id is not None` is purely semantic — a send with no
            # topic thread has nowhere to re-post, and falling back to the
            # General thread for a re-submit would be wrong, so the seam
            # stays unwired and the failure reads «no answer round».
            mixup_answer=(
                _mixup_answer if data.get("send_id") and thread_id is not None else None
            ),
            # T41: no ✅ press to commit at any more — the answer's own posting
            # is what tells the manager's card.
            answer_posted=_answer_posted,
        ),
    )
    # F2-12: the lab has no speaker map — its known-id set is `seen_message_ids`.
    # queue №9: the SUBJECT of this turn is the newest file-bearing line of the
    # batch — after C22's `own_batch` cut that IS the file being escalated, so
    # every answer hangs under the form it is about instead of floating free.
    # None when the batch carries no file (plain operator chatter): the marker
    # then stays the only channel, exactly as before.
    default_reply_to = next(
        (ln.message_id for ln in reversed(lines) if ln.file_id and ln.message_id),
        None,
    )
    return ObserverSeam(
        on_reply_posted=fate_hook,
        reply_targets=reply_targets,
        default_reply_to=default_reply_to,
        # T41: the lab's answers post DIRECTLY. An operator confirming his own
        # words to himself was a press between the room and the manager that
        # added nothing — the doctor keeps its screen, where a verdict is a
        # decision somebody signs.
        confirm_screen=False,
    )


def build_lab_batch_runner(container: AsyncContainer) -> TopicBatchRunner:
    """Register-per-surface runner: the conductor calls this with one topic's
    buffered lines → ONE batched lab composer turn."""

    async def run(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        async with container() as request:
            registry = await request.get(dict[int, LabConfig])
            repo = await request.get(LabRepository)
            manager = await request.get(LabDialogProcessManager)
            bot = await request.get(Bot)
            storage = await request.get(BaseStorage)
            queue = await request.get(TopicTurnQueue)
            lab_room = _cfg_and_room_for_chat(registry, key.chat_id)
            if lab_room is None:
                # DROPPED commits (deletes) the lines — must page the error
                # topic, never vanish silently (post-work finding; the enqueue
                # gate accepted these lines under a config that has since gone).
                logger.error(
                    "topic_batch_dropped_no_config",
                    chat_id=key.chat_id,
                    thread_id=key.thread_id,
                    lines=[ln.text for ln in lines],
                )
                return TurnOutcome.DROPPED
            cfg, room = lab_room
            thread_id = key.thread_id
            send: LabSend | None = None
            if thread_id is None or thread_id == GENERAL_THREAD_ID:
                # fix-3 §4.19 (item t): General is board-only, so nothing should
                # ever be batched from it. Reaching here means a line slipped
                # past the guard — drop it LOUD rather than drive a dialog that
                # no longer exists.
                logger.error(
                    "topic_batch_dropped_general",
                    chat_id=key.chat_id,
                    lines=[ln.text for ln in lines],
                )
                return TurnOutcome.DROPPED
            else:
                send = await repo.by_thread(thread_id)
                if send is None:
                    # error, not warning: DROPPED deletes a human's lines —
                    # error-handling.md §3 requires the error-topic page.
                    logger.error(
                        "topic_batch_dropped_no_case",
                        chat_id=key.chat_id,
                        thread_id=thread_id,
                        lines=[ln.text for ln in lines],
                    )
                    return TurnOutcome.DROPPED
                dialog_key = send.id
                # fix-6 T2b (owner 2026-07-28): her NAME alone — the lab never
                # learns her program; the panel is its whole knowledge of her.
                place = send.snapshot.get("passport_name") or "—"
            force_lang(room.language)
            state = FSMContext(
                storage=storage,
                key=StorageKey(
                    bot_id=bot.id,
                    chat_id=key.chat_id,
                    user_id=key.chat_id,
                    thread_id=key.thread_id,
                ),
            )
            data = await _enter_dialog(
                state, cfg=cfg, send=send, initiator_id=lines[0].from_id
            )
            first_turn = not data.get("first_turn_done")
            if first_turn:
                # The observer STATE head on the first turn (girl topics only —
                # General lines were dropped above, fix-3 §4.19).
                place = await _with_observer_head(
                    place, await request.get(ProposalStateReader), key
                )
            expected = await _lab_expected_line(
                data, send=send, first_turn=first_turn, thread_id=thread_id
            )
            # f8b row 17 / C13: reply→file resolution on girl topics — General
            # lines never reach here (fix-3 §4.19 drop above). One round-trip.
            resolved = await _resolve_lab_replies(request, key, lines)
            prompt = _compose_prompt(
                place,
                lines,
                first_turn=first_turn,
                rebuild=info.rebuild_streak > 0,
                expected=expected,
                resolved=resolved,
            )
            reply_target = next(
                (
                    ln.reply_to_message_id
                    for ln in reversed(lines)
                    if ln.reply_to_message_id is not None
                ),
                None,
            )
            # f8a T6 (clarify #5, design §4.3): dialog_msg_ids tracks BOT messages
            # ONLY (via append_dialog_msgs) so the A4 keyboard-strip only ever
            # touches bot messages, never what the operator typed (nothing is
            # deleted — F2-53 §8).
            seen = _accumulate_seen_ids(data, lines)
            updates: dict[str, Any] = {
                "first_turn_done": True,
                "expected_line": expected,
                "seen_message_ids": seen,
            }
            if reply_target is not None:
                updates["reply_target"] = reply_target
            await state.update_data(**updates)
            flow_run_id = str(data["flow_run_id"])
            log_extra: dict[str, Any] = {
                "flow_run_id": flow_run_id,
                "lab_id": cfg.lab_id,
                "send_id": data.get("send_id"),
            }
            logger.info("lab_dialog_turn", input=prompt, batch=len(lines), **log_extra)
            observer_seam = await _lab_observer_seam(
                request, state, key, data, lines, frozenset(seen)
            )
            sender = await request.get(GroupSender)
            deps = _deps(
                cfg,
                room=room,
                dialog_key=dialog_key,
                bot=bot,
                manager=manager,
                state=state,
                thread_id=thread_id,
                data=data,
                group_sender=sender,
                expected=expected,
                observer_seam=observer_seam,
            )
            pending = (
                None
                if info.force_post
                else (lambda: queue.has_newer_than(key, len(lines)))
            )
            # T44: the open-question stamp is GONE with the relay-duty belt
            # that read it. It cost two DB reads per turn to answer a question
            # nobody asks any more — «did the answer leave the room» — on a
            # surface where the manager IS in the room.
            # T41: NO confirm lift. The lift/restore protocol exists to pull a
            # pressable button before re-judging and put it back if nothing
            # changed — and this surface has no pressable buttons left. The
            # DOCTOR runner still drives it, unchanged.
            return await run_topic_turn(
                deps,
                prompt=prompt,
                tool_context=_tool_context(
                    bot=bot,
                    container=request,
                    telegram_id=lines[-1].from_id,
                    lab_send_id=(int(data["send_id"]) if data.get("send_id") else None),
                    # Ownership anchor for by-number file reads (IDOR belt):
                    # the girl of THIS topic (seeded by _enter_dialog); the
                    # general topic carries None and by-number reads refuse.
                    contact_id=(
                        int(data["contact_id"]) if data.get("contact_id") else None
                    ),
                ),
                log_extra=log_extra,
                pending_input=pending,
                failure_streak=info.failure_streak,
            )

    return run
