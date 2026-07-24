"""Telegram album mechanics — one home for the file→album build+post (f8b §2
choice 3 / §4.9). Files ride as ONE media group posted directly under a
proposal / record message via `GroupSender`, video items included (closing the
preview's missing-video gap).

Telegram homogeneity (telegram-features/references/messages.md, the
Media-Albums homogeneity bullet): photos and
videos may share ONE album; documents must be a document-only album. Albums are
2–10 items; a single file rides its own kind-dispatched send.

Caption position (fix-1 F2-55, owner's live «ПРОБА-2»): a caption belongs on the
LAST item — Telegram renders it UNDER the whole pack, where a first-item caption
renders MID-pack. Every bot album with text follows this.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram.types import (
    InputMediaDocument,
    InputMediaPhoto,
    InputMediaVideo,
)

from libs.models.enums import FileKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiogram.types import MediaUnion

    from libs.telegram.group_sender import GroupSender

type FilePair = tuple[str, FileKind]  # (file_id, kind) — the snapshot 3-way

_ALBUM_MAX = 10


def input_media_for(kind: str, file_id: str, caption: str | None = None) -> MediaUnion:
    """One album item by its snapshot kind (photo/video/document 3-way) — one
    home (moved out of `relay_executor._input_media`)."""
    if kind == "photo":
        return InputMediaPhoto(media=file_id, caption=caption)
    if kind == "video":
        return InputMediaVideo(media=file_id, caption=caption)
    return InputMediaDocument(media=file_id, caption=caption)


def partition_for_albums(files: Sequence[FilePair]) -> list[list[FilePair]]:
    """Split into Telegram-legal albums: photos+videos group together,
    documents group separately; each partition chunked at <=10, input order
    preserved inside each partition."""
    visual: list[FilePair] = [f for f in files if f[1] in ("photo", "video")]
    documents: list[FilePair] = [f for f in files if f[1] not in ("photo", "video")]
    parts: list[list[FilePair]] = []
    for group in (visual, documents):
        for start in range(0, len(group), _ALBUM_MAX):
            parts.append(group[start : start + _ALBUM_MAX])
    return parts


async def post_file_albums(
    sender: GroupSender,
    chat_id: int,
    thread_id: int,
    files: Sequence[FilePair],
) -> list[int]:
    """Post the pairs directly under the current message: a single file → one
    kind-dispatched send; each >=2 chunk → ONE `send_media_group`. Returns every
    posted message id in order. Raises `TelegramAPIError` — callers own the
    degrade (an album is enhancement, never a required post)."""
    posted: list[int] = []
    for part in partition_for_albums(files):
        if len(part) == 1:
            file_id, kind = part[0]
            posted.append(await _send_single(sender, chat_id, thread_id, file_id, kind))
        else:
            media = [input_media_for(kind, fid) for fid, kind in part]
            msgs = await sender.send_media_group(
                chat_id, media, message_thread_id=thread_id
            )
            posted.extend(m.message_id for m in msgs)
    return posted


async def _send_single(
    sender: GroupSender, chat_id: int, thread_id: int, file_id: str, kind: str
) -> int:
    if kind == "photo":
        sent = await sender.send_photo(chat_id, file_id, message_thread_id=thread_id)
    elif kind == "video":
        sent = await sender.send_video(chat_id, file_id, message_thread_id=thread_id)
    else:
        sent = await sender.send_document(chat_id, file_id, message_thread_id=thread_id)
    return int(sent.message_id)
