"""Shared lab-card post/edit helpers — the ONE place a checklist card is created
or repainted (fix-2a T1).

Board create, topic create/rebuild, and every in-place repaint route through
these so a render change lands on a single site.

queue №10 (2026-08-06): the card is a RICH message now, not a photo with an HTML
caption. The NAMES and the call sites are unchanged on purpose — the ast-grep
rule `use-card-ops-edit-card-caption` and every caller keep working — only the
bodies moved to `send_rich_message` / `edit_message_text(rich_message=…)`. Two
consequences worth stating where a reader will look for them:
- the message is no longer a photo message, so `editMessageCaption` does not
  apply; the passport rides INSIDE the tree as the first block instead;
- `expanded` is gone from every signature. The CLIENT expands a collapsed group
  now, so there is no bot-side state to pass (and none to persist).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)

from apps.lab.features.board.card_dates import NO_CARD_DATES, CardDates
from apps.lab.features.board.render import CardPlace, card_keyboard
from apps.lab.features.board.rich_card import build_rich_card
from libs.telegram.file_send import resolve_kind

if TYPE_CHECKING:
    from aiogram.types import InlineKeyboardMarkup, InputRichMessage, Message

    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.services.passport_photo_source import PassportPhotoSource
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# A disposable card must not turn a committed transition into error-topic noise
# (handlers.md §18) — a stale/deleted card edit is suppressed + logged at WARNING.
_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)


def _photo_for_block(photo: str | None) -> str | None:
    """The passport id ONLY when it may ride `InputRichBlockPhoto`.

    That block takes an `InputMediaPhoto`, so a passport stored under a DOCUMENT
    id would fail the send exactly the way bug №1 failed — the card simply shows
    no top image instead (queue §3's general rule: choose from the stored kind,
    never assume)."""
    if photo is None:
        return None
    kind = resolve_kind(photo, stored_kind=None, mime=None)
    return photo if kind == "photo" else None


async def post_card_photo(  # noqa: PLR0913
    sender: GroupSender,
    *,
    group_id: int,
    thread_id: int,
    photo: str,
    send: LabSend,
    snapshot: LabSnapshot,
    place: CardPlace,
    jump_url: str | None,
    manager: str | None,
    photo_source: PassportPhotoSource | None,
    dates: CardDates = NO_CARD_DATES,
    card_url: str | None = None,
) -> Message:
    """Post the checklist card — the ONE place a card is created (board create +
    topic create/rebuild).

    The passport is the FIRST block and renders as the message's top image
    (owner, probe 4504). `photo_source` is kept in the signature because callers
    hold it and the two-rooms phase will need the mime again; the rich path does
    not re-upload — an id that cannot be a photo block simply yields a card with
    no picture, which is strictly better than the crash it replaced.

    `card_url` is the topic copy's link back to the board card (T32); the board
    copy ignores it, exactly as the topic copy ignores `jump_url`."""
    _ = photo_source
    return await sender.send_rich_message(
        group_id,
        build_rich_card(
            send,
            snapshot,
            manager=manager,
            dates=dates,
            photo_file_id=_photo_for_block(photo),
        ),
        message_thread_id=thread_id,
        reply_markup=card_keyboard(
            send,
            place=place,
            collected=snapshot.collected,
            jump_url=jump_url,
            card_url=card_url,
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
    jump_url: str | None,
    manager: str | None,
    dates: CardDates = NO_CARD_DATES,
    log_event: str = "lab_board_edit_failed",
    card_url: str | None = None,
) -> bool:
    """Repaint a live card in ONE edit — the block tree AND its keyboard.

    Returns whether the edit LANDED (fix-4 F2-62's lab half): a caller that
    cannot tell a repaint from a lost card can only be silent about it.

    The WHOLE tree is re-sent every time, deliberately: `is_open=False` is an
    INPUT-only field Telegram never echoes back (proven live at T10), so the
    collapse preference has to travel with each edit."""
    return await edit_card_rich_raw(
        sender,
        group_id,
        message_id,
        build_rich_card(
            send,
            snapshot,
            manager=manager,
            dates=dates,
            photo_file_id=_photo_for_block(send.passport_file_id),
        ),
        card_keyboard(
            send,
            place=place,
            collected=snapshot.collected,
            jump_url=jump_url,
            card_url=card_url,
        ),
        log_event=log_event,
    )


async def edit_card_rich_raw(
    sender: GroupSender,
    group_id: int,
    message_id: int,
    rich_message: InputRichMessage,
    kb: InlineKeyboardMarkup | None,
    *,
    log_event: str = "lab_board_edit_failed",
) -> bool:
    """The low-level card repaint shared by the send-aware helper and the
    tombstone path (which already holds its own tree). Owns the _EDIT_ERRORS
    suppress + warn so no caller re-implements it, and REPORTS whether the edit
    landed (fix-4 F2-62). `kb=None` strips the keyboard (the tombstone path).

    Was `edit_card_caption_raw` until queue №10 turned the card into a rich
    message: there is no caption to edit any more."""
    try:
        await sender.edit_message_text(
            group_id,
            message_id,
            rich_message=rich_message,
            reply_markup=kb,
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
