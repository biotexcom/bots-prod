"""Service protocols for visa_bot domain."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from aiogram import Bot

from visa_bot.models.ocr import PassportOcrResult


@runtime_checkable
class PassportPhotoRecognizer(Protocol):
    """Recognizes passport data from a photo."""

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult: ...
