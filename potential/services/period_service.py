"""PeriodService -- Track A event-write orchestration.

Each method takes primitives (no Telegram types). Builds the event payload
per `db-schema.md` + `period-flow.md`, calls `EventWriter` (single append)
or `complete_and_schedule` (atomic 2-event transaction).

Card refresh is the handler's job -- the service stays Telegram-free so it
can be unit-tested with a single AsyncMock.

PM-S4-10 timezone note: callers MUST pass `business_today()` (or a business-tz
date derived from user input) for the `expected_date` / `start_date` / etc.
parameters. The service blindly `.isoformat()`s what it's given; passing UTC
dates will drift day-count math on the render side.
"""

from __future__ import annotations

from datetime import date

import structlog

from potential.models.enums import EventType, ReasonCode
from potential.repositories.protocols import EventBulkWriter, EventWriter

logger = structlog.get_logger(__name__)


class PeriodService:
    __slots__ = ("_bulk", "_writer")

    def __init__(
        self,
        *,
        writer: EventWriter,
        bulk: EventBulkWriter,
    ) -> None:
        self._writer = writer
        self._bulk = bulk

    async def save_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        expected_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_SCHEDULED,
            payload={
                "kind": "period_waiting",
                "expected_date": expected_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "period_waiting_saved",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def complete_period_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_waiting_event_id: int,
        period_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_COMPLETED,
            payload={
                "previous_event_id": previous_waiting_event_id,
                "reason_code": ReasonCode.PERIOD_STARTED.value,
                "period_date": period_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "period_waiting_completed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            period_date=period_date.isoformat(),
        )
        return eid

    async def start_coke_from_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_waiting_event_id: int,
        start_date: date,
    ) -> tuple[int, int]:
        completed_id, scheduled_id = await self._bulk.complete_and_schedule(
            contact_id=contact_id,
            completed_event_type=EventType.ACTION_COMPLETED,
            completed_payload={
                "previous_event_id": previous_waiting_event_id,
                "reason_code": ReasonCode.PERIOD_STARTED.value,
            },
            scheduled_event_type=EventType.ACTION_SCHEDULED,
            scheduled_payload={
                "kind": "coke_course",
                "start_date": start_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "coke_started_from_waiting",
            contact_id=contact_id,
            telegram_id=telegram_id,
            completed_id=completed_id,
            scheduled_id=scheduled_id,
        )
        return completed_id, scheduled_id

    async def reschedule_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_expected_date: date,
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
                "new_expected_date": new_expected_date.isoformat(),
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru,
                "full_uz": full_uz,
            },
            created_by=telegram_id,
        )
        logger.info(
            "period_waiting_rescheduled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def cancel_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.PERIOD_CANCELLED.value,
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru or short_ru,
                "full_uz": full_uz or short_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info(
            "period_waiting_cancelled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def finish_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        end_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_COMPLETED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.COKE_COURSE_FINISHED.value,
                "end_date": end_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "coke_finished",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            end_date=end_date.isoformat(),
        )
        return eid

    async def stop_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        stop_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.STOPPED_COKE.value,
                "stop_date": stop_date.isoformat(),
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru or short_ru,
                "full_uz": full_uz or short_uz,
            },
            created_by=telegram_id,
        )
        logger.info(
            "coke_stopped",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def extend_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_start_date: date,
        short_ru: str = "",
        short_uz: str = "",
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.COKE_EXTENDED,
            payload={
                "previous_event_id": previous_event_id,
                "start_date": new_start_date.isoformat(),
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru,
                "full_uz": full_uz,
            },
            created_by=telegram_id,
        )
        logger.info(
            "coke_extended",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid
