"""Named-DM composer (f8c Task 10, extracted from RelayExecutor._compose_dm).

Locked rule 8 (caption position REVISED by owner F2-55, live «ПРОБА-2»): text +
1 file → one captioned send; text + N same-kind files → one album with the
caption on the LAST item — Telegram then renders it UNDER the whole pack, where
the old first-item caption rendered MID-pack (an over-`_CAPTION_MAX` caption
goes as a separate text message first, the files STILL album, uncaptioned); mixed
kinds (or a lone over-cap file) → the text message first, then bare per-file
sends. Kinds are the snapshot
3-way (photo/video/document). DMs ride plain `bot.*` (NOT the 20/min group
budget). Two surfaces share it: the doctor manager-relay and the lab General
relay (PLACE rule 2). NOT for group posts — those ride
`libs.telegram.group_sender`/`media_albums`; the DM caption/album rules here
differ (the media_albums wrong-abstraction tripwire — this is a MOVE, not a
merge)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from libs.telegram.media_albums import input_media_for

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiogram import Bot
    from aiogram.types import MediaUnion, Message

    from libs.telegram.media_albums import FilePair

_CAPTION_MAX = 1024


async def send_named_dm(
    bot: Bot, chat_id: int, text: str, files: Sequence[FilePair]
) -> list[int]:
    """Deliver `text` + `files` as a named DM per locked rule 8. Returns the
    posted message ids (the C12 pairing anchors are the caller's concern)."""
    caption_fits = len(text) <= _CAPTION_MAX
    kinds = {k for _, k in files}
    if not files:
        msg = await bot.send_message(chat_id=chat_id, text=text)
        return [msg.message_id]
    if len(files) == 1 and caption_fits:
        fid, kind = files[0]
        sent = await _send_one(bot, chat_id, fid, kind, caption=text)
        return [sent.message_id]
    if len(kinds) == 1 and len(files) > 1:
        return await _send_album(bot, chat_id, text, files, caption_fits=caption_fits)
    # mixed kinds, or one file with an oversize caption: text first, then bare
    return await _send_text_then_bare_files(bot, chat_id, text, files)


async def _send_album(
    bot: Bot,
    chat_id: int,
    text: str,
    files: Sequence[FilePair],
    *,
    caption_fits: bool,
) -> list[int]:
    """Same-kind, multi-file branch: one media-group album, caption on the LAST
    item when it fits (F2-55 — it then renders under the whole pack), else the
    text rides a separate lead message."""
    media_kind = files[0][1]
    last = len(files) - 1
    media: list[MediaUnion] = [
        input_media_for(media_kind, fid, text if (i == last and caption_fits) else None)
        for i, (fid, _kind) in enumerate(files)
    ]
    ids: list[int] = []
    if not caption_fits:
        msg = await bot.send_message(chat_id=chat_id, text=text)
        ids.append(msg.message_id)
    sent_group = await bot.send_media_group(chat_id=chat_id, media=media)
    ids.extend(m.message_id for m in sent_group)
    return ids


async def _send_text_then_bare_files(
    bot: Bot, chat_id: int, text: str, files: Sequence[FilePair]
) -> list[int]:
    """Mixed-kind (or one file with an oversize caption) branch: the text first,
    then every file bare (no caption)."""
    msg = await bot.send_message(chat_id=chat_id, text=text)
    ids = [msg.message_id]
    for fid, kind in files:
        sent = await _send_one(bot, chat_id, fid, kind, caption=None)
        ids.append(sent.message_id)
    return ids


async def _send_one(
    bot: Bot, chat_id: int, fid: str, kind: str, *, caption: str | None
) -> Message:
    """One file by its snapshot kind (`video` keeps native playback — the
    snapshot registry is a photo/document/video 3-way, УЗИ videos are real
    relay content)."""
    if kind == "photo":
        return await bot.send_photo(chat_id=chat_id, photo=fid, caption=caption)
    if kind == "video":
        return await bot.send_video(chat_id=chat_id, video=fid, caption=caption)
    return await bot.send_document(chat_id=chat_id, document=fid, caption=caption)
