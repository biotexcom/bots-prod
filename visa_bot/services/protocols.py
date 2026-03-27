"""Service protocols — ISP-split by consumer use-case."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from aiogram import Bot

    from visa_bot.models.add_girl_result import AddGirlResult


@runtime_checkable
class PassportPhotoRecognizer(Protocol):
    """OCR pipeline — recognize passport photo for visa bot."""

    async def recognize(self, file_id: str, bot: Bot) -> object: ...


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
