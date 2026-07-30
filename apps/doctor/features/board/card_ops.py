"""Shared doctor-card post/edit helpers — the ONE place a doctor card is created
or its keyboard repainted (D7 mirror of the lab card_ops; a distinct copy because
the doctor card takes a precomposed caption + keyboard, not a send/snapshot).

The caption is sent HTML (`_CARD_PARSE_MODE`) — the composer already HTML-escapes
every embedded free field, so the only tags in a caption are the ones we emit.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)

from libs.telegram.file_send import SendOpts, send_as_photo_or_document

if TYPE_CHECKING:
    from aiogram.types import InlineKeyboardMarkup, Message, ReplyParameters

    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# A disposable card must not turn a committed post into error-topic noise
# (handlers.md §18) — a stale/deleted card edit is suppressed + logged at WARNING.
_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)

_CARD_PARSE_MODE = "HTML"


async def post_card_photo(
    sender: GroupSender,
    *,
    group_id: int,
    thread_id: int,
    photo: str,
    caption: str,
    kb: InlineKeyboardMarkup,
    reply_parameters: ReplyParameters | None = None,
) -> Message:
    """Post the passport photo as the doctor board/topic card (caption + kb).
    `reply_parameters` chains a secondary round's card to the previous round's
    (ф6 §4.8-3).

    fix-3 §4.4: a passport that rode a DOCUMENT file_id used to 400 here exactly
    as it did on the lab board. This surface holds no files repo, so it cannot
    re-upload the bytes for the photo look — it degrades to a document post
    carrying the same caption and keyboard, which is a card either way."""
    return await send_as_photo_or_document(
        sender,
        group_id,
        photo,
        thread_id=thread_id,
        mime=None,
        opts=SendOpts(
            caption=caption,
            reply_markup=kb,
            parse_mode=_CARD_PARSE_MODE,
            reply_parameters=reply_parameters,
        ),
    )


async def edit_card_keyboard(
    sender: GroupSender,
    group_id: int,
    message_id: int,
    kb: InlineKeyboardMarkup | None,
) -> None:
    """Repaint a live card's keyboard only (topic-appeared / list toggle). Suppress
    + warn on _EDIT_ERRORS — a stale card must never noise the error topic."""
    try:
        await sender.edit_message_reply_markup(group_id, message_id, kb)
    except _EDIT_ERRORS as exc:
        logger.warning(
            "doctor_board_edit_failed", message_id=message_id, error=exc.message
        )


async def edit_card_caption(
    sender: GroupSender,
    group_id: int,
    message_id: int,
    caption: str,
    kb: InlineKeyboardMarkup,
) -> bool:
    """Repaint a live card's caption + keyboard in ONE edit (a caption-only edit
    would strip the buttons). Suppress + warn on _EDIT_ERRORS.

    Returns whether the edit LANDED (fix-4 F2-62). Suppressing the error is
    right — a stale card must not noise the error topic — but returning nothing
    left the caller unable to tell a repaint from a lost twin, which is exactly
    how a girl's topic card kept an old verdict-less caption forever. The `try`
    still wraps only the edit call (error-handling-patterns §4)."""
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
            # The card already shows exactly this content — the edit LANDED in
            # every sense that matters. Reporting False here would misread a
            # benign 400 as a LOST twin and F2-62 would post a duplicate card
            # (reachable: GroupSender's no-op dedup is in-memory, so the first
            # repeat edit after a restart reaches Telegram — the heal path's
            # documented crash window).
            logger.debug("doctor_board_edit_not_modified", message_id=message_id)
            return True
        logger.warning(
            "doctor_board_edit_failed", message_id=message_id, error=exc.message
        )
        return False
    return True
