"""The ONE seam that repaints EVERY copy of a send's checklist card.

Owner ruling, live 2026-08-05 (queue §7): «any change to a girl repaints BOTH lab
cards AT ONCE — the manager must never press anything to see the truth». Before
this module the estate had TWO repaint paths: `LabIntakeService._sync_card` did
both copies, while `SendService._edit_board_card` did the BOARD one only — so a
came / no-show / rename / program-switch left the pinned topic card showing
yesterday's state until somebody re-opened the topic.

It lives beside `card_ops` rather than on either service because the two callers
sit in different Dishka scopes: `LabIntakeService` is APP-scoped and `SendService`
is REQUEST-scoped, so neither may hold the other. Both construct `CardSyncDeps`
from what they already have; a caller with no files repository simply skips the
photo re-upload on a recreate, exactly as `post_card_photo` already handles.

Every write still goes through `card_ops` (the `use-card-ops-edit-card-caption`
ast-grep rule) and through the paced `GroupSender` (`test_no_direct_group_io`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import asyncpg
import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramServerError,
)

from apps.lab.features.board.card_dates import card_dates_for
from apps.lab.features.board.card_ops import edit_card_caption, post_card_photo
from apps.lab.features.board.render import force_lang, jump_url_for
from apps.lab.services.passport_photo_source import PassportPhotoSource
from libs.rooms.models import RoomLanguage
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.repositories.lab_repo import LabRepository
    from libs.files.repo import FilesRepository
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# The F2-62 recreate path's "degrade, never fail" set — transient-complete per
# error-handling.md §5 (the doctor twin's `_DEGRADE_ERRORS` mirror).
#
# `TelegramNotFound` JOINED the set at T7 and is not a mechanical carry-over.
# aiogram makes it a SIBLING of `TelegramBadRequest`, not a subclass, so the
# inherited tuple let «chat not found» / «message not found» escape — harmless
# while only the intake path recreated (its caller is a background task), but
# T7 hands the recreate to `SendService`'s four tails, where it runs AFTER a
# COMMITTED transition. A repaint may never turn a committed came/no-show into
# an exception, and `card_ops._EDIT_ERRORS` already lists this type for the
# edit half — the send half was simply narrower than its own intent.
_RECREATE_DEGRADE = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramServerError,
)

type CardCopy = Literal["topic", "board"]


@dataclass(frozen=True, slots=True)
class CardSyncDeps:
    """What repainting a card needs, bundled so either scope can build it.

    `files` + `bot` are the photo-look source used ONLY when a lost copy has to
    be re-posted; a caller that holds no files repository passes neither and the
    recreate degrades to the stored id."""

    sender: GroupSender
    repo: LabRepository
    files: FilesRepository | None = None
    bot: Bot | None = None


async def sync_card_copies(
    deps: CardSyncDeps,
    *,
    send_id: int,
    group_id: int,
    snapshot: LabSnapshot,
    language: RoomLanguage | None = None,
) -> None:
    """Repaint EVERY copy of a send's checklist card from one snapshot.

    Both copies now render IDENTICALLY: queue №10 made the card a rich message
    whose groups the CLIENT expands, so the persisted expand state (F2-54) is
    gone and the two differ only by their keyboards — the topic copy carries none
    (it already lives in the topic). Each carries its OWN, because an edit that
    omits `reply_markup` would strip the buttons. A copy that no longer edits is
    LOST (F2-62), not benign: it is paged and re-posted, and each recreate
    degrades on its own so a failed topic re-post never skips the board.
    """
    send = await deps.repo.get(send_id)
    if send is None:
        msg = f"lab_send {send_id} vanished before its cards could be repainted"
        raise ValueError(msg)
    manager = await deps.repo.manager_pseudonym(send_id)
    dates = await card_dates_for(deps.repo, send)
    # None means «keep the caller's» — a DEFAULT here would silently
    # overrule the room this copy is being painted into, which is exactly
    # what it did when the parameter was introduced with one (T30 caught it:
    # both rooms' cards came out in the same language).
    if language is not None:
        force_lang(language)
    # A card repaint that fails must NOT be silent (code-review F1): the shared
    # helper suppresses only benign edit errors and logs `lab_card_sync_failed`
    # at WARNING (the distinct analytics key for this path).
    topic_ok = snapshot.header_message_id is not None and await edit_card_caption(
        deps.sender,
        group_id=group_id,
        message_id=snapshot.header_message_id,
        send=send,
        snapshot=snapshot,
        place="topic",
        jump_url=None,
        manager=manager,
        dates=dates,
        log_event="lab_card_sync_failed",
    )
    board_ok = send.board_message_id is not None and await edit_card_caption(
        deps.sender,
        group_id=group_id,
        message_id=send.board_message_id,
        send=send,
        snapshot=snapshot,
        place="board",
        jump_url=jump_url_for(group_id, send),
        manager=manager,
        dates=dates,
        log_event="lab_card_sync_failed",
    )
    # Only a card that EXISTED and went missing is recreated; a send with no
    # board card yet is the normal pre-surface state and belongs to
    # `ensure_surface`.
    recreates: tuple[tuple[CardCopy, bool], ...] = (
        ("topic", snapshot.header_message_id is not None and not topic_ok),
        ("board", send.board_message_id is not None and not board_ok),
    )
    for copy, lost in recreates:
        if not lost:
            continue
        try:
            await _recreate_card(deps, send, group_id, snapshot, manager, copy=copy)
        except (*_RECREATE_DEGRADE, asyncpg.PostgresError, asyncpg.InterfaceError):
            logger.exception(
                "lab_card_copy_recreate_failed", send_id=send.id, copy=copy
            )


async def _recreate_card(
    deps: CardSyncDeps,
    send: LabSend,
    group_id: int,
    snapshot: LabSnapshot,
    manager: str | None,
    *,
    copy: CardCopy,
) -> None:
    """F2-62: re-post a lost twin and rebind it, so the pair converges with no
    manual UPDATE.

    The topic copy mirrors `BoardService.post_topic_anchor` (post → pin →
    persist) and the board copy mirrors `SendService.ensure_surface`'s post
    block. They are re-implemented rather than called: those two live in the
    REQUEST scope this seam cannot reach from the APP-scoped caller. Keep the
    three-step shape in sync with them — a THIRD copy of it is the moment to
    extract a shared helper."""
    is_topic = copy == "topic"
    thread_id = send.topic_thread_id if is_topic else GENERAL_THREAD_ID
    _card_lost(
        send.id,
        copy,
        snapshot.header_message_id if is_topic else send.board_message_id,
    )
    if thread_id is None:
        # The topic itself is gone, not just the card — `open_topic` posts a
        # fresh anchor when the operator next opens it (F2-32 lazy rebuild).
        return
    msg = await post_card_photo(
        deps.sender,
        group_id=group_id,
        thread_id=thread_id,
        photo=send.passport_file_id,
        send=send,
        snapshot=snapshot,
        place=copy,
        jump_url=None if is_topic else jump_url_for(group_id, send),
        manager=manager,
        # fix-3 §4.4: a caller that holds both halves keeps the photo look on the
        # re-created twin too; one that does not simply posts the stored id.
        photo_source=(
            PassportPhotoSource(files=deps.files, bot=deps.bot)
            if deps.files is not None and deps.bot is not None
            else None
        ),
        dates=await card_dates_for(deps.repo, send),
    )
    if is_topic:
        # Bind FIRST: a pin failure must not orphan the fresh post — with the id
        # unbound, every later sync would recreate yet another duplicate card
        # instead of reusing this one.
        await deps.repo.set_header_message_id(send.id, msg.message_id)
        try:
            await deps.sender.pin_chat_message(
                group_id, msg.message_id, disable_notification=True
            )
        except _RECREATE_DEGRADE:
            logger.exception("lab_card_recreate_pin_failed", send_id=send.id)
    else:
        await deps.repo.set_board_message_id(send.id, msg.message_id)
    logger.info(
        "lab_card_copy_recreated",
        send_id=send.id,
        copy=copy,
        message_id=msg.message_id,
    )


def _card_lost(send_id: int, copy: str, message_id: int | None) -> None:
    """The F2-62 page: a twin card vanished. ERROR — nothing else notices, and
    the two copies would silently disagree until someone opened the topic."""
    logger.error(
        "lab_card_copy_lost", send_id=send_id, copy=copy, message_id=message_id
    )
