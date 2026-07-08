"""Shared lab-card post/edit helpers — the ONE place a checklist card is created
or repainted (fix-2a T1).

Board create, topic create/rebuild, and every in-place caption edit route through
these so the item-5 (collapsed) and item-14 (card→HTML) flips land on a single
site. Renders assume the caller already set `force_uz()` (card_caption /
card_keyboard also force it). `parse_mode` stays None here — T2 flips the card
class to HTML via `_CARD_PARSE_MODE`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)

from apps.lab.features.board.intake_render import card_caption
from apps.lab.features.board.render import card_keyboard

if TYPE_CHECKING:
    from aiogram.types import InlineKeyboardMarkup, Message

    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# A disposable card must not turn a committed transition into error-topic noise
# (handlers.md §18) — a stale/deleted card edit is suppressed + logged at WARNING.
_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)


async def post_card_photo(
    sender: GroupSender,
    *,
    group_id: int,
    thread_id: int,
    photo: str,
    send: LabSend,
    snapshot: LabSnapshot,
    place: Literal["board", "topic"],
    expanded: bool,
    jump_url: str | None,
    has_topic: bool = False,
) -> Message:
    """Post the passport photo as a checklist card (caption + keyboard) — the ONE
    place a card is created (board create + topic create/rebuild)."""
    return await sender.send_photo(
        group_id,
        photo,
        message_thread_id=thread_id,
        caption=card_caption(send, snapshot, expanded=expanded),
        reply_markup=card_keyboard(
            send,
            place=place,
            expanded=expanded,
            collected=snapshot.collected,
            jump_url=jump_url,
            has_topic=has_topic,
        ),
        parse_mode=None,
    )


async def edit_card_caption(
    sender: GroupSender,
    *,
    group_id: int,
    message_id: int,
    send: LabSend,
    snapshot: LabSnapshot,
    place: Literal["board", "topic"],
    expanded: bool,
    jump_url: str | None,
    has_topic: bool = False,
    log_event: str = "lab_board_edit_failed",
) -> None:
    """Repaint a live card's caption + keyboard in ONE edit (a markup-less caption
    edit would strip the buttons). Suppress + warn on _EDIT_ERRORS."""
    await edit_card_caption_raw(
        sender,
        group_id,
        message_id,
        card_caption(send, snapshot, expanded=expanded),
        card_keyboard(
            send,
            place=place,
            expanded=expanded,
            collected=snapshot.collected,
            jump_url=jump_url,
            has_topic=has_topic,
        ),
        log_event=log_event,
    )


async def edit_card_caption_raw(
    sender: GroupSender,
    group_id: int,
    message_id: int,
    caption: str,
    kb: InlineKeyboardMarkup,
    *,
    log_event: str = "lab_board_edit_failed",
) -> None:
    """The low-level card-caption edit shared by the send-aware helper and the
    precomputed toggle path (which already holds caption+kb). Owns the
    _EDIT_ERRORS suppress + warn so no caller re-implements it."""
    try:
        await sender.edit_message_caption(
            group_id,
            message_id,
            caption,
            reply_markup=kb,
            parse_mode=None,
        )
    except _EDIT_ERRORS as exc:
        logger.warning(log_event, message_id=message_id, error=exc.message)
