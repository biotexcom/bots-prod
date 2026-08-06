"""The ONE type-aware single-file sender (fix-3 §4.4).

A stored Telegram file_id may be posted only through the method matching the
type it was uploaded as: a document id sent with `sendPhoto` gets «can't use
file of type Document as Photo» — the live 2026-07-30 lab-board crash. Every
surface that posts a STORED (or relayed) file therefore resolves its kind here
and dispatches through `send_file`, instead of hardcoding one method.

Three functions, one concept each:
- `resolve_kind` — stored truth first, mime second, the id prefix last.
- `send_file` — kind → method (photo / video / document).
- `send_as_photo_or_document` — the «photo look» arm for CARDS: a document that
  is really an image is re-uploaded so the card shows a picture, and anything
  that cannot become a photo degrades to a document post with the same caption
  and keyboard. Never a crash, never a silent drop.

`libs.telegram.media_albums.input_media_for` stays its own table: it dispatches
InputMedia CLASSES for an album, this one dispatches send METHODS for a single
file. DM file traffic keeps `libs.telegram.dm_files` (its caption/album rules
differ — the recorded wrong-abstraction tripwire).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.types import BufferedInputFile

from libs.files.pdf_preview import first_page_jpeg, is_pdf

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiogram import Bot
    from aiogram.types import (
        InlineKeyboardMarkup,
        InputFile,
        Message,
        ReplyParameters,
    )

    from libs.models.enums import FileKind

logger = structlog.get_logger(__name__)

# Telegram file_id families (the LAST-resort hint — an id carries its own type).
_KIND_BY_ID_PREFIX: Final[dict[str, FileKind]] = {
    "AgAC": "photo",
    "BAAC": "video",
    "BQAC": "document",
}
_ID_PREFIX_LEN: Final = 4

# Everything a document send accepts; only a photo id survives a photo send —
# so an unknown kind goes out as a document.
_FALLBACK_KIND: Final[FileKind] = "document"

_KINDS: Final = frozenset({"photo", "video", "document"})

# Telegram's own wording when a stored id may not ride the method we picked
# («Bad Request: can't use file of type Document as Photo»). Kept narrow on
# purpose: every OTHER 400 is a bug of ours and must surface, not degrade.
_WRONG_FILE_TYPE: Final = ("as photo", "wrong file identifier", "wrong padding")


def _is_wrong_file_type(exc: TelegramBadRequest) -> bool:
    low = (exc.message or "").lower()
    return any(marker in low for marker in _WRONG_FILE_TYPE)


class FileSendApi(Protocol):
    """The bot-shaped transport subset this module drives — satisfied by
    `libs.telegram.group_sender.GroupSender` (paced group traffic) and by
    aiogram `Bot`. Deliberately NOT `topics.topic_service.GroupApi`: that port
    declares no `reply_markup` on the video/document sends, and the photo-look
    degrade must keep a card's keyboard when it falls back to a document.

    `message_thread_id` is `int | None` because aiogram's own is: a DM has no
    thread, and queue №1 put the brain's DM replies through this dispatcher too.
    A None thread is the same wire shape `GroupSender` already produces for the
    General topic, so nothing about group traffic changed."""

    async def send_photo(
        self,
        chat_id: int,
        photo: InputFile | str,
        *,
        message_thread_id: int | None,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        """Post a photo (a photo file_id, or fresh bytes)."""
        ...

    async def send_video(
        self,
        chat_id: int,
        video: InputFile | str,
        *,
        message_thread_id: int | None,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        """Post a video (a video file_id, or fresh bytes)."""
        ...

    async def send_document(
        self,
        chat_id: int,
        document: InputFile | str,
        *,
        message_thread_id: int | None,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
        reply_parameters: ReplyParameters | None = None,
    ) -> Message:
        """Post any file as a document — the kind that accepts every id."""
        ...


class PhotoLookSource(Protocol):
    """What a surface must know about a stored file to give it the photo look:
    its recorded mime, and its raw bytes on demand.

    A PORT, defined with its consumer (`python-layered-architecture`): the lab's
    `apps.lab.services.passport_photo_source.PassportPhotoSource` satisfies it
    structurally, so `libs` never imports `apps`. A surface that holds no files
    repository passes None instead and simply skips the re-upload."""

    async def mime_of(self, file_id: str) -> str | None:
        """The mime recorded at capture time, or None when the file has no row."""
        ...

    async def fetch_bytes(self, file_id: str) -> bytes | None:
        """The file's raw bytes, or None when they cannot be had."""
        ...


@dataclass(frozen=True, slots=True)
class SendOpts:
    """How the message carrying the file is decorated — one value the photo and
    the document arm both post with, so a degrade can never silently drop a
    card's caption or its keyboard."""

    caption: str | None = None
    parse_mode: str | None = None
    reply_markup: InlineKeyboardMarkup | None = None
    reply_parameters: ReplyParameters | None = None


_PLAIN: Final = SendOpts()


def resolve_kind(
    file_id: str, *, stored_kind: str | None, mime: str | None
) -> FileKind:
    """Which send method this file_id may ride.

    Precedence: what we STORED about the file (`files.mime`'s row kind or a
    capture's content type) → the mime family → the id prefix → document. Never
    guessed from surrounding context: the id's own type is the only truth
    Telegram enforces."""
    if stored_kind in _KINDS:
        return stored_kind  # type: ignore[return-value]  # narrowed by _KINDS
    if mime is not None:
        if mime.startswith("image/"):
            return "photo"
        if mime.startswith("video/"):
            return "video"
        return _FALLBACK_KIND
    return _KIND_BY_ID_PREFIX.get(file_id[:_ID_PREFIX_LEN], _FALLBACK_KIND)


async def send_file(
    api: FileSendApi,
    chat_id: int,
    file_id: InputFile | str,
    kind: FileKind,
    *,
    thread_id: int | None,
    opts: SendOpts = _PLAIN,
) -> Message:
    """Post one file by its KIND — the 3-way method dispatch every surface
    shares. The branch stays explicit rather than a dict of bound methods:
    aiogram names the file parameter differently per method (photo / video /
    document), so a dict collapses them to an untypable union."""
    logger.debug("file_send_dispatched", kind=kind, chat_id=chat_id)
    if kind == "photo":
        return await api.send_photo(
            chat_id,
            file_id,
            message_thread_id=thread_id,
            caption=opts.caption,
            parse_mode=opts.parse_mode,
            reply_markup=opts.reply_markup,
            reply_parameters=opts.reply_parameters,
        )
    if kind == "video":
        return await api.send_video(
            chat_id,
            file_id,
            message_thread_id=thread_id,
            caption=opts.caption,
            parse_mode=opts.parse_mode,
            reply_markup=opts.reply_markup,
            reply_parameters=opts.reply_parameters,
        )
    return await api.send_document(
        chat_id,
        file_id,
        message_thread_id=thread_id,
        caption=opts.caption,
        parse_mode=opts.parse_mode,
        reply_markup=opts.reply_markup,
        reply_parameters=opts.reply_parameters,
    )


async def send_as_photo_or_document(
    api: FileSendApi,
    chat_id: int,
    file_id: str,
    *,
    thread_id: int | None,
    mime: str | None,
    fetch_bytes: Callable[[], Awaitable[bytes | None]] | None = None,
    opts: SendOpts = _PLAIN,
) -> Message:
    """Post a file that WANTS to look like a photo (a card's passport image).

    Four steps, knowledge first and guessing last:
    1. the id is a photo id → send it (the normal case — F2-28 normalizes a
       document passport to a photo at save time);
    2. the stored mime is neither an image NOR a PDF → send the document, no
       doomed photo call;
    3. an image behind a non-photo id → re-upload the bytes so the card renders
       a picture (the save-time rule applied again at post time); a PDF scan →
       its FIRST PAGE is rendered and that picture rides out instead (owner
       2026-07-30: «на карточке паспорт должен быть фото, не документ»);
    4. nothing known → TRY the photo, and degrade to the document only when
       Telegram itself says the id is of the wrong type. Any other 400 (a bad
       caption, an over-long text) PROPAGATES — degrading there would mask a
       real bug behind a differently-looking card.

    `fetch_bytes` returns None when the bytes cannot be had: the closure owns
    its own error handling, which keeps this module storage-agnostic."""
    is_image = mime is not None and mime.startswith("image/")
    # A PDF cannot become a photo by re-upload — its first page is DRAWN.
    drawable = is_image or is_pdf(mime)
    if resolve_kind(file_id, stored_kind=None, mime=None) == "photo":
        return await send_file(
            api, chat_id, file_id, "photo", thread_id=thread_id, opts=opts
        )
    if mime is None:
        try:
            return await send_file(
                api, chat_id, file_id, "photo", thread_id=thread_id, opts=opts
            )
        except TelegramBadRequest as exc:
            if not _is_wrong_file_type(exc):
                raise
            logger.warning(
                "file_send_photo_look_degraded", reason=str(exc), chat_id=chat_id
            )
    elif drawable and fetch_bytes is not None:
        data = await fetch_bytes()
        if data is not None and is_pdf(mime):
            # CPU-bound render — off the event loop (single-worker uvicorn).
            data = await asyncio.to_thread(first_page_jpeg, data)  # None → doc post
        if data is None:
            logger.warning(
                "file_send_photo_look_degraded", reason="no_bytes", chat_id=chat_id
            )
        else:
            try:
                return await send_file(
                    api,
                    chat_id,
                    BufferedInputFile(data, filename="photo.jpg"),
                    "photo",
                    thread_id=thread_id,
                    opts=opts,
                )
            except (
                TelegramBadRequest,
                TelegramNetworkError,
                TelegramServerError,
            ) as exc:
                logger.warning(
                    "file_send_photo_look_degraded", reason=str(exc), chat_id=chat_id
                )
    return await send_file(
        api, chat_id, file_id, "document", thread_id=thread_id, opts=opts
    )


async def upload_bytes_as_photo(
    bot: Bot, chat_id: int, data: bytes, *, filename: str = "photo.jpg"
) -> str | None:
    """Turn raw image bytes into a PHOTO file_id, leaving no trace.

    The bytes ride out as a silent DM, the resulting photo id is read off the
    reply, and the carrier message is deleted at once — the only way to mint a
    photo id for bytes that arrived as a document (F2-28). None when Telegram
    refuses the upload or answers without photo sizes: the caller keeps the
    document id and degrades loudly."""
    try:
        sent = await bot.send_photo(
            chat_id=chat_id,
            photo=BufferedInputFile(data, filename=filename),
            disable_notification=True,
        )
    except (TelegramBadRequest, TelegramNetworkError, TelegramServerError) as exc:
        logger.warning("file_send_photo_upload_failed", reason=str(exc))
        return None
    if not sent.photo:  # a send_photo reply always carries sizes
        logger.warning("file_send_photo_upload_failed", reason="no_photo_sizes")
        return None
    photo_id = str(sent.photo[-1].file_id)
    try:
        await bot.delete_message(chat_id, sent.message_id)
    except (TelegramBadRequest, TelegramNetworkError, TelegramServerError) as exc:
        # The id is already ours — an undeleted carrier is cosmetic, never a
        # reason to lose the normalized photo.
        logger.warning("file_send_photo_flash_undeleted", reason=str(exc))
    return photo_id
