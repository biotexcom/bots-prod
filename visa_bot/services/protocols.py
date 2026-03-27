"""Service protocols for visa_bot domain."""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from aiogram import Bot

from visa_bot.models.add_girl_result import AddGirlResult
from visa_bot.models.ocr import PassportOcrResult


@runtime_checkable
class PassportPhotoRecognizer(Protocol):
    """Recognizes passport data from a photo."""

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult: ...


@runtime_checkable
class GirlCreator(Protocol):
    """Creates a new girl with passport from OCR data."""

    async def create_girl(
        self,
        *,
        first_name: str,
        last_name: str,
        patronymic: str | None,
        date_of_birth: date,
        passport_number: str,
        valid_until: date,
        file_id: str,
    ) -> AddGirlResult: ...
