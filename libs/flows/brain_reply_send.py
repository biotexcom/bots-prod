"""How a brain turn's reply reaches the room — text, one photo, or an album.

Split out of `brain_dialog` at vision-speed T10 (the engine sat at the 1000-line
file cap and the album dispatch pushed it over). This module owns the SENDING
concern only: it decides nothing about the turn, it just puts the composed body
+ keyboard + whitelisted photo ids on the wire, through the flood-aware
`GroupSender` for group traffic and the raw `bot` on a DM.

The album shape is `post_group_confirm`'s, reused rather than re-derived:
Telegram takes the caption on the LAST album item (F2-55 — it renders under the
whole pack) and accepts NO `reply_markup` on an album at all, so the keyboard
rides its own trailing message.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from libs.telegram.llm_message import send_llm_text
from libs.telegram.markdown_html import md_to_telegram_html
from libs.telegram.media_albums import input_media_for
from libs.templates.flows import FlowPrompts

if TYPE_CHECKING:
    from aiogram.types import (
        InlineKeyboardMarkup,
        MediaUnion,
        Message,
        ReplyParameters,
    )

    from libs.flows.brain_dialog import BrainTurnDeps

# Telegram's caption ceiling; over it the body travels as its own message.
CAPTION_MAX = 1024
# Telegram's album ceiling — the same limit `libs.telegram.media_albums`
# partitions on; more candidates chunk into successive albums.
ALBUM_MAX = 10


async def send_reply(
    deps: BrainTurnDeps,
    body: str,
    keyboard: InlineKeyboardMarkup | None,
    photo_ids: tuple[str, ...],
    reply_parameters: ReplyParameters | None = None,
) -> list[int]:
    """Send the turn's reply. 0 photos → text. 1 photo → a captioned photo (the
    keyboard rides it). 2+ → albums of ≤10 with the body as the caption of the
    LAST item and the keyboard on its OWN trailing message. `reply_parameters`
    (F2-12) anchors the FIRST sent message. Returns every sent id, in order."""
    if not photo_ids:
        msgs = await send_llm_text(
            deps.bot,
            deps.target.chat_id,
            body,
            reply_markup=keyboard,
            message_thread_id=deps.target.thread_id,
            sender=deps.group_sender,
            reply_parameters=reply_parameters,
        )
        return [m.message_id for m in msgs]
    if len(photo_ids) == 1:
        return await _send_single(deps, body, keyboard, photo_ids[0], reply_parameters)
    return await _send_albums(deps, body, keyboard, photo_ids, reply_parameters)


async def _send_single(
    deps: BrainTurnDeps,
    body: str,
    keyboard: InlineKeyboardMarkup | None,
    photo_id: str,
    reply_parameters: ReplyParameters | None,
) -> list[int]:
    caption = md_to_telegram_html(body)
    if len(caption) <= CAPTION_MAX:
        msg = await send_photo(
            deps,
            photo_id,
            caption=caption,
            parse_mode="HTML",
            reply_markup=keyboard,
            reply_parameters=reply_parameters,
        )
        return [msg.message_id]
    photo_msg = await send_photo(deps, photo_id, reply_parameters=reply_parameters)
    msgs = await send_llm_text(
        deps.bot,
        deps.target.chat_id,
        body,
        reply_markup=keyboard,
        message_thread_id=deps.target.thread_id,
        sender=deps.group_sender,
    )
    return [photo_msg.message_id, *(m.message_id for m in msgs)]


async def _send_albums(
    deps: BrainTurnDeps,
    body: str,
    keyboard: InlineKeyboardMarkup | None,
    photo_ids: tuple[str, ...],
    reply_parameters: ReplyParameters | None,
) -> list[int]:
    """2+ faces in one message (case-bank C37 principle 3)."""
    caption = md_to_telegram_html(body)
    caption_fits = len(caption) <= CAPTION_MAX
    ids: list[int] = []
    chunks = [photo_ids[i : i + ALBUM_MAX] for i in range(0, len(photo_ids), ALBUM_MAX)]
    for ci, chunk in enumerate(chunks):
        last_album = ci == len(chunks) - 1
        if len(chunk) == 1:
            # Telegram takes 2-10 items per sendMediaGroup — an 11th/21st face
            # (a 1-long remainder chunk) travels as a plain photo, the same
            # guard `libs.telegram.media_albums.post_file_albums` carries.
            tail_caption = caption if (last_album and caption_fits) else None
            msg = await send_photo(
                deps,
                chunk[0],
                caption=tail_caption,
                parse_mode="HTML" if tail_caption else None,
                reply_parameters=reply_parameters if ci == 0 else None,
            )
            ids.append(msg.message_id)
            continue
        media = [
            input_media_for(
                "photo",
                fid,
                caption
                if (last_album and caption_fits and i == len(chunk) - 1)
                else None,
            )
            for i, fid in enumerate(chunk)
        ]
        msgs = await send_album(deps, media, reply_parameters if ci == 0 else None)
        ids.extend(m.message_id for m in msgs)
    # An album carries no reply_markup, so the keyboard always needs a carrier.
    # When the body already rode the pack as a caption, the carrier is the short
    # confirm question rather than a duplicate of the whole body.
    carrier = FlowPrompts.confirm_question() if caption_fits else body
    msgs = await send_llm_text(
        deps.bot,
        deps.target.chat_id,
        carrier,
        reply_markup=keyboard,
        message_thread_id=deps.target.thread_id,
        sender=deps.group_sender,
    )
    return [*ids, *(m.message_id for m in msgs)]


async def send_photo(
    deps: BrainTurnDeps,
    photo_id: str,
    *,
    caption: str | None = None,
    parse_mode: str | None = None,
    reply_markup: InlineKeyboardMarkup | None = None,
    reply_parameters: ReplyParameters | None = None,
) -> Message:
    """One photo out — through the flood-aware gateway for GROUP traffic
    (fix-1 F2-21), raw `bot` on DM surfaces."""
    if deps.group_sender is not None:
        assert deps.target.thread_id is not None
        return await deps.group_sender.send_photo(
            deps.target.chat_id,
            photo_id,
            message_thread_id=deps.target.thread_id,
            caption=caption,
            parse_mode=parse_mode,
            reply_markup=reply_markup,
            reply_parameters=reply_parameters,
        )
    return await deps.bot.send_photo(
        chat_id=deps.target.chat_id,
        photo=photo_id,
        caption=caption,
        parse_mode=parse_mode,
        reply_markup=reply_markup,
        message_thread_id=deps.target.thread_id,
        reply_parameters=reply_parameters,
    )


async def send_album(
    deps: BrainTurnDeps,
    media: list[MediaUnion],
    reply_parameters: ReplyParameters | None,
) -> list[Message]:
    """One album out — the paced gateway for GROUP traffic, raw `bot` on DM."""
    if deps.group_sender is not None:
        assert deps.target.thread_id is not None
        return await deps.group_sender.send_media_group(
            deps.target.chat_id,
            media,
            message_thread_id=deps.target.thread_id,
            reply_parameters=reply_parameters,
        )
    return await deps.bot.send_media_group(
        chat_id=deps.target.chat_id,
        media=media,
        message_thread_id=deps.target.thread_id,
        reply_parameters=reply_parameters,
    )
