"""What the stored passport file really is, and its bytes when a card wants to
show it as a picture (fix-3 §4.4).

The board/topic card posts `LabSend.passport_file_id`. That id is normally a
PHOTO id (F2-28 normalizes a document upload at save time), but the normalize
can decline — a PDF scan, or a transient Telegram failure — and then the id is
a DOCUMENT one. `libs.telegram.file_send.send_as_photo_or_document` needs two
facts to keep the card looking like a card: the stored mime, and the raw bytes.
Both live here so the sender itself stays storage-agnostic.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
)

from libs.telegram.download import download_file_bytes

if TYPE_CHECKING:
    from aiogram import Bot

    from libs.files.repo import FilesRepository

logger = structlog.get_logger(__name__)

# A look is never worth an exception: every fetch failure degrades to a document
# post (the caption + keyboard still land).
_FETCH_DEGRADE = (
    TelegramBadRequest,
    TelegramNotFound,
    TelegramForbiddenError,
    TelegramNetworkError,
)


class PassportPhotoSource:
    """The board card's photo-look source: a passport file's stored mime and,
    on demand, its raw bytes."""

    __slots__ = ("_bot", "_files")

    def __init__(self, *, files: FilesRepository, bot: Bot) -> None:
        self._files = files
        self._bot = bot

    async def mime_of(self, file_id: str) -> str | None:
        """The mime recorded when the file was captured — None when the file has
        no row (an id relayed from elsewhere)."""
        row = await self._files.by_telegram_file_id(file_id)
        return row.mime if row is not None else None

    async def fetch_bytes(self, file_id: str) -> bytes | None:
        """The file's raw bytes, straight from Telegram — the same route the
        save-time passport normalize takes. None when Telegram will not give
        them up; the caller then posts the document instead. The transient-blip
        retry lives in `libs.telegram.download` (fix-3 Post-work:
        `bot.download` is not covered by the session-level retry middleware)."""
        try:
            return await download_file_bytes(self._bot, file_id)
        except _FETCH_DEGRADE as exc:
            logger.warning(
                "lab_passport_bytes_unavailable", file_id=file_id, reason=str(exc)
            )
            return None
