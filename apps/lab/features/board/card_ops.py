"""Shared lab-card post/edit helpers — the ONE place a checklist card is created
or repainted (fix-2a T1).

Board create, topic create/rebuild, and every in-place caption edit route through
these so the item-5 (collapsed) and item-14 (card→HTML) flips land on a single
site. Renders assume the caller already set `force_uz()` (card_caption /
card_keyboard also force it). Every card carries a bold manager pseudonym → the
caption is sent HTML (`_CARD_PARSE_MODE`); `card_caption` escapes each embedded
free field so the only tags are ours. The plain operator/verdict/ladder/dialog
text keeps a None parse mode at its own sites (frozen by the T2 drift-lock).
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)

from apps.lab.features.board.card_dates import NO_CARD_DATES, CardDates
from apps.lab.features.board.intake_render import card_caption
from apps.lab.features.board.render import CardPlace, card_keyboard
from libs.telegram.file_send import SendOpts, send_as_photo_or_document

if TYPE_CHECKING:
    from aiogram.types import InlineKeyboardMarkup, Message

    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.services.passport_photo_source import PassportPhotoSource
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# A disposable card must not turn a committed transition into error-topic noise
# (handlers.md §18) — a stale/deleted card edit is suppressed + logged at WARNING.
_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)

# The card caption carries a bold manager pseudonym (item 14) → it MUST render as
# HTML. `card_caption` escapes every embedded free field via md_to_telegram_html,
# so the only tags in the caption are the ones we emit (injection/parse-safe).
# This is the SINGLE card parse_mode — the plain operator/verdict/ladder text
# keeps a None parse mode at its own sites (T2 drift-lock freezes the boundary).
_CARD_PARSE_MODE = "HTML"


async def post_card_photo(  # noqa: PLR0913
    sender: GroupSender,
    *,
    group_id: int,
    thread_id: int,
    photo: str,
    send: LabSend,
    snapshot: LabSnapshot,
    place: CardPlace,
    expanded: bool,
    jump_url: str | None,
    manager: str | None,
    photo_source: PassportPhotoSource | None,
    dates: CardDates = NO_CARD_DATES,
) -> Message:
    """Post the passport photo as a checklist card (caption + keyboard) — the ONE
    place a card is created (board create + topic create/rebuild).

    The passport id is USUALLY a photo id (F2-28 normalizes a document upload at
    save), but when that declined the card must still appear: fix-3 §4.4 routes
    every card post through the photo-look sender, which re-uploads an image
    document as a photo and otherwise degrades to a document post carrying the
    same caption and keyboard. `photo_source` is the byte/mime source; None (a
    surface that holds no files repo) simply skips the re-upload — it never
    reinstates the old `can't use file of type Document as Photo` crash."""
    return await send_as_photo_or_document(
        sender,
        group_id,
        photo,
        thread_id=thread_id,
        mime=await photo_source.mime_of(photo) if photo_source is not None else None,
        fetch_bytes=(
            partial(photo_source.fetch_bytes, photo)
            if photo_source is not None
            else None
        ),
        opts=SendOpts(
            caption=card_caption(
                send, snapshot, expanded=expanded, manager=manager, dates=dates
            ),
            reply_markup=card_keyboard(
                send,
                place=place,
                expanded=expanded,
                collected=snapshot.collected,
                jump_url=jump_url,
            ),
            parse_mode=_CARD_PARSE_MODE,
        ),
    )


async def edit_card_caption(  # noqa: PLR0913
    sender: GroupSender,
    *,
    group_id: int,
    message_id: int,
    send: LabSend,
    snapshot: LabSnapshot,
    place: CardPlace,
    expanded: bool,
    jump_url: str | None,
    manager: str | None,
    dates: CardDates = NO_CARD_DATES,
    log_event: str = "lab_board_edit_failed",
) -> bool:
    """Repaint a live card's caption + keyboard in ONE edit (a markup-less caption
    edit would strip the buttons). Suppress + warn on _EDIT_ERRORS.

    Returns whether the edit LANDED — fix-4 F2-62's lab half: the owner asked
    for the doctor's twin-card rule to be checked here too, and a caller that
    cannot tell a repaint from a lost card can only be silent about it."""
    return await edit_card_caption_raw(
        sender,
        group_id,
        message_id,
        card_caption(send, snapshot, expanded=expanded, manager=manager, dates=dates),
        card_keyboard(
            send,
            place=place,
            expanded=expanded,
            collected=snapshot.collected,
            jump_url=jump_url,
        ),
        log_event=log_event,
    )


async def edit_card_caption_raw(
    sender: GroupSender,
    group_id: int,
    message_id: int,
    caption: str,
    kb: InlineKeyboardMarkup | None,
    *,
    log_event: str = "lab_board_edit_failed",
) -> bool:
    """The low-level card-caption edit shared by the send-aware helper and the
    precomputed toggle path (which already holds caption+kb). Owns the
    _EDIT_ERRORS suppress + warn so no caller re-implements it, and REPORTS
    whether the edit landed (fix-4 F2-62).
    kb=None strips the keyboard (the tombstone path). Renders HTML like every card
    (the lab card boundary, fix-2a §4.14) — callers must HTML-escape any embedded
    free field in `caption`."""
    try:
        await sender.edit_message_caption(
            group_id,
            message_id,
            caption,
            reply_markup=kb,
            parse_mode=_CARD_PARSE_MODE,
        )
    except _EDIT_ERRORS as exc:
        if "message is not modified" in str(exc):
            # Already showing exactly this content — the edit LANDED. False
            # here would misread a benign 400 as a LOST twin and F2-62 would
            # re-post a duplicate card (the GroupSender no-op dedup is
            # in-memory, so a repeat edit after a restart reaches Telegram).
            logger.debug("lab_board_edit_not_modified", message_id=message_id)
            return True
        logger.warning(log_event, message_id=message_id, error=exc.message)
        return False
    return True
