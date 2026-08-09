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
from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog
from aiogram import F, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig, lab_for_chat
from apps.lab.features.board.render import OPERATOR_ROOM_LANGUAGE, force_lang
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.models.enums import SpeakerRole, Surface
from libs.rooms.models import RoomLanguage
from libs.rooms.roster import RoomRoster
from libs.telegram.direct_address import is_direct_address
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend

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
        roster: FromDishka[RoomRoster],
    ) -> None:
        await submit_lab_dialog_line(
            msg, state, registry, repo, conductor, sender, roster
        )

    return router


@dataclass(frozen=True, slots=True)
class _DialogTarget:
    """Which lab and which live send a line's girl-topic resolved to — bundled
    so `submit_lab_dialog_line` need not re-derive `cfg`/`thread_id` after the
    accept check."""

    cfg: LabConfig
    send: LabSend
    thread_id: int


async def _resolve_dialog_target(
    msg: Message,
    registry: dict[int, LabConfig],
    repo: LabRepository,
) -> _DialogTarget | None:
    """Which live send this line belongs to, or None for one of three honest
    reasons a line is not the dialog's to take (see below, at each check)."""
    cfg = lab_for_chat(registry, msg.chat.id)
    if cfg is None:
        return None
    # Owner, 2026-08-07: «они не будут к боту обращаться, они только писать
    # могут как диалог с узбекской — в этом вся логика». Claude lives in the
    # lab's OWN room and nowhere else. The other room is a copy people who do
    # not read Uzbek can write into: their words reach the operator through the
    # mirror, and the operator is the one who talks to Claude.
    #
    # Stated HERE on purpose. The same outcome already happened by accident —
    # `by_thread` reads `lab_sends.topic_thread_id`, which holds the PRIMARY
    # room's thread, so a secondary-room line found no send and was dropped as
    # «plain group chatter». That is the right behaviour reached by the wrong
    # road: it was invisible, it said nothing true in the log, and it would
    # have silently changed the day those columns move onto the surface rows.
    if msg.chat.id != cfg.primary_room.group_id:
        logger.info(
            "lab_dialog_line_not_in_primary_room",
            chat_id=msg.chat.id,
            message_id=msg.message_id,
        )
        return None
    thread_id = msg.message_thread_id
    # fix-3 §4.19 (item t): only a GIRL's topic feeds the dialog — General
    # is board-only and its messages are deleted by the guard before they
    # reach here (this is the belt, not the braces). F-2A-1: real General
    # messages arrive with message_thread_id=None.
    if thread_id is None or thread_id == GENERAL_THREAD_ID:
        return None
    send = await repo.by_thread(thread_id)
    if send is None:
        # A girl topic with no live send is plain group chatter.
        return None
    return _DialogTarget(cfg=cfg, send=send, thread_id=thread_id)


async def submit_lab_dialog_line(
    msg: Message,
    state: FSMContext,
    registry: dict[int, LabConfig],
    repo: LabRepository,
    conductor: TopicTurnConductor,
    sender: GroupSender,
    roster: RoomRoster | None = None,
) -> None:
    """Decide whether one line is Claude's to answer, and enqueue it if so.

    Enqueue-only (§4.18-A6): the cfg + girl-topic accept check decides only
    whether to TAKE the line; the send snapshot for composition is the runner's.
    A module-level function so the decision can be exercised without a container
    — the handler above is one line of delegation."""
    assert msg.from_user is not None
    assert msg.bot is not None
    target = await _resolve_dialog_target(msg, registry, repo)
    if target is None:
        return
    # lab-one §4.1: the lab writing in her topic is the room being alive —
    # it touches `last_activity_at` (the sweep that read it is gone — T43;
    # the watchman's staleness clocks still do). The send is already
    # fetched by the accept check above; no second query.
    await repo.touch_activity(target.send.id)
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
            send_id=target.send.id,
            thread_id=target.thread_id,
            message_id=msg.message_id,
        )
        return
    # Owner 2026-08-09: the brain answers ONLY this lab's own operators.
    # A doctor, a clinic manager, the owner — their words are mirrored to the
    # other room like any line, but they never wake Claude: the lab room's
    # dialog is the lab's, and mixed-role chatter must not command the filing.
    if roster is not None:
        role = await roster.role_of(target.cfg.lab_id, msg.from_user.id)
        if role is not SpeakerRole.LAB_OPERATOR:
            logger.info(
                "lab_dialog_line_not_operator",
                send_id=target.send.id,
                role=role.value if role is not None else None,
                user_id=msg.from_user.id,
                message_id=msg.message_id,
            )
            return
    force_lang(target.cfg.primary_room.language)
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
        TopicKey(chat_id=msg.chat.id, thread_id=target.thread_id),
        line,
        # Every line that gets this far is addressed to him, so every one of
        # them flushes the batch — the debounce exists for the lines this
        # handler now drops before they are ever queued.
        urgent=True,
    )
