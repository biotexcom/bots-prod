"""AddGirlService — creates a new girl + passport from OCR data."""

from __future__ import annotations

from datetime import date

import structlog

from visa_bot.models.add_girl_result import AddGirlResult
from visa_bot.repositories.protocols import GirlWriter, PassportWriter

logger = structlog.get_logger(__name__)


class AddGirlService:
    """Creates a girl + passport in DB."""

    __slots__ = ("_girls", "_passports")

    def __init__(self, girls: GirlWriter, passports: PassportWriter) -> None:
        self._girls = girls
        self._passports = passports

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
    ) -> AddGirlResult:
        """Create a new girl and her passport."""
        girl = await self._girls.create(
            first_name=first_name,
            last_name=last_name,
            patronymic=patronymic,
            date_of_birth=date_of_birth,
            status="active",
            current_country="uz",
        )
        full_name = " ".join(
            part for part in (last_name, first_name, patronymic) if part
        )
        passport = await self._passports.create(
            girl_id=girl.id,
            passport_number=passport_number,
            full_name=full_name,
            valid_until=valid_until,
            is_current=True,
            file_id=file_id,
        )
        logger.info("girl_created", girl_id=str(girl.id))
        return AddGirlResult(girl=girl, passport=passport)
