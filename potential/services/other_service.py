"""OtherService -- Track C event-write orchestration (Phase S6).

Each method takes primitives (no Telegram types). Builds the event payload
per `db-schema.md` + `other-flow.md`, calls `EventWriter` (single append).
Track C uses single-event writes only (no compound transitions like the
WAITING_PERIOD -> COKE_ACTIVE handover that needs `complete_and_schedule`).

Card refresh is the handler's job -- the service stays Telegram-free so it
can be unit-tested with a single AsyncMock.

Timezone contract (mirrors PeriodService PM-S4-10): callers MUST pass
`business_today()` (or a business-tz date derived from user input) for the
`end_date` / `new_end_date` parameters. The service blindly `.isoformat()`s
what it's given; passing UTC dates will drift day-count math on the render
side.
"""

from __future__ import annotations

from datetime import date

import structlog

from potential.models.enums import EventType, ReasonCode
from potential.repositories.protocols import EventWriter

logger = structlog.get_logger(__name__)


class OtherService:
    __slots__ = ("_writer",)

    def __init__(self, *, writer: EventWriter) -> None:
        self._writer = writer

    async def save_waiting_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        end_date: date,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_SCHEDULED,
            payload={
                "kind": "other",
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru or short_ru,
                "full_uz": full_uz or short_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
                "end_date": end_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "other_scheduled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def complete_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        completion_date: date | None = None,
    ) -> int:
        payload: dict[str, object] = {
            "previous_event_id": previous_event_id,
            "reason_code": ReasonCode.DONE.value,
        }
        if completion_date is not None:
            payload["completion_date"] = completion_date.isoformat()
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_COMPLETED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "other_completed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def reschedule_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_end_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_EXTENDED,
            payload={
                "previous_event_id": previous_event_id,
                "new_end_date": new_end_date.isoformat(),
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru,
                "full_uz": full_uz,
            },
            created_by=telegram_id,
        )
        logger.info(
            "other_rescheduled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def cancel_other(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        cancel_date: date | None = None,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        payload: dict[str, object] = {
            "previous_event_id": previous_event_id,
            "reason_code": ReasonCode.OTHER_CANCELLED.value,
            "short_ru": short_ru,
            "short_uz": short_uz,
            "full_ru": full_ru or short_ru,
            "full_uz": full_uz or short_uz,
            "original_lang": original_lang,
            "normalized_by_llm": normalized_by_llm,
        }
        if cancel_date is not None:
            payload["cancel_date"] = cancel_date.isoformat()
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "other_cancelled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid
