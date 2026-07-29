"""AnalysisService -- Track B event-write orchestration.

Each method takes primitives (no Telegram types). Builds the event payload
per `db-schema.md` + `analyses-flow.md`, calls `EventWriter` (single append)
or `EventBulkWriter.append_many` (atomic 2-event transaction).

Card refresh is the handler's job -- the service stays Telegram-free so it
can be unit-tested with two AsyncMocks (writer + bulk).

The class deliberately groups 14 methods on one domain (Track B event-write
orchestration). Single responsibility, stateless pool-wrapper, zero shared
mutable state. Justified above the patterns.md §9 7-method threshold by the
domain's proportional complexity (treatment + verdict + doctor + program = 4
sub-aggregates; the analyses-appointment writes moved to the brain dialog in
1d Task 15/C8). S4 PeriodService had 6 methods for 2 sub-aggregates.

Event ordering: record_verdict_treatment + record_verdict_rejected use
EventBulkWriter.append_many(events_in_order) -- the list-order MUST be
preserved by the repository (created_at ties broken by serial id, monotonic
within one transaction). The per-stage Track B folds process events in
(created_at, id) order, so swapping the result and the follow-up event would
corrupt state.

Timezone contract: callers MUST pass the business today (or a business-tz
date derived from user input) for date parameters. The service blindly
isoformats provided dates; passing UTC dates will drift day-count math.
"""

from __future__ import annotations

from datetime import date

import structlog

from apps.potential.common.action_payload import (
    ManagerReason,
    extend_action_payload,
)
from apps.potential.models.enums import (
    EventType,
    ProgramType,
    ReasonCode,
)
from apps.potential.repositories.protocols import (
    EventBulkWriter,
    EventWriter,
    ProgramTypeWriter,
)

logger = structlog.get_logger(__name__)


class AnalysisService:
    __slots__ = ("_bulk", "_program_type_writer", "_writer")

    def __init__(
        self,
        *,
        writer: EventWriter,
        bulk: EventBulkWriter,
        program_type_writer: ProgramTypeWriter,
    ) -> None:
        self._writer = writer
        self._bulk = bulk
        self._program_type_writer = program_type_writer

    async def complete_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        completion_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": ReasonCode.TREATMENT_COMPLETED.value,
                "completion_date": completion_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "treatment_completed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            completion_date=completion_date.isoformat(),
        )
        return eid

    async def record_verdict_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_analysis_event_id: int,
        original_lang: str,
        normalized_by_llm: bool,
        treatment_end_date: date,
        full_ru: str = "",
        full_uz: str = "",
    ) -> tuple[int, int]:
        # ANALYSIS_RESULT MUST come BEFORE ACTION_SCHEDULED(treatment) --
        # compute_treatment reads result first to enable the active-treatment
        # transition.
        ids = await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ANALYSIS_RESULT.value,
                    "payload": {
                        "previous_event_id": previous_analysis_event_id,
                        "verdict": "treatment_needed",
                        "full_ru": full_ru,
                        "full_uz": full_uz,
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ACTION_SCHEDULED.value,
                    "payload": {
                        "kind": "treatment",
                        "full_ru": full_ru,
                        "full_uz": full_uz,
                        "end_date": treatment_end_date.isoformat(),
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
            ],
        )
        logger.info(
            "analysis_verdict_treatment_recorded",
            contact_id=contact_id,
            telegram_id=telegram_id,
            result_id=ids[0],
            scheduled_id=ids[1],
        )
        return ids[0], ids[1]

    async def record_conveyor_treatment(  # noqa: PLR0913
        self,
        *,
        contact_id: int,
        telegram_id: int,
        verdict_event_id: int,
        plan_step: int,
        original_lang: str,
        normalized_by_llm: bool,
        treatment_end_date: date,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        """ф6 GRILL-9: a conveyor cure-first treatment — ONE ACTION_SCHEDULED
        (NO legacy ANALYSIS_RESULT pair, which would dead-end on a girl with no
        scheduled_event_id). The {verdict_event_id, plan_step} stamp marks the
        doctor's plan step started (T1 fold)."""
        ids = await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ACTION_SCHEDULED.value,
                    "payload": {
                        "kind": "treatment",
                        "full_ru": full_ru,
                        "full_uz": full_uz,
                        "end_date": treatment_end_date.isoformat(),
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                        "verdict_event_id": verdict_event_id,
                        "plan_step": plan_step,
                    },
                    "created_by": telegram_id,
                },
            ],
        )
        logger.info(
            "analysis_conveyor_treatment_recorded",
            contact_id=contact_id,
            telegram_id=telegram_id,
            scheduled_id=ids[0],
            plan_step=plan_step,
        )
        return ids[0]

    async def prolong_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        original_lang: str,
        normalized_by_llm: bool,
        new_end_date: date,
        reason: ManagerReason | None = None,
    ) -> int:
        # «📅 Продлить» MOVES the treatment end date, so it is the reschedule
        # the brain flags («Reason Quality» §3b / «Treatment» §Manage). The
        # reason rides ONE value object — three parallel args would push this
        # signature past the argument cap.
        said = reason or ManagerReason()
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_EXTENDED,
            payload=extend_action_payload(
                previous_event_id=previous_event_id,
                full_ru=said.full_ru,
                full_uz=said.full_uz,
                important=said.important,
                extra={
                    "new_end_date": new_end_date.isoformat(),
                    "original_lang": original_lang,
                    "normalized_by_llm": normalized_by_llm,
                },
            ),
            created_by=telegram_id,
        )
        logger.info(
            "treatment_prolonged",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def cancel_treatment_not_treated(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        cancel_date: date,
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
                "reason_code": ReasonCode.NOT_TREATED.value,
                "cancel_date": cancel_date.isoformat(),
                "full_ru": full_ru,
                "full_uz": full_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info(
            "treatment_cancelled_not_treated",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def set_program_type(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        program_type: str,
    ) -> bool:
        """Upsert program_type. Returns True if the column changed, False if
        it already matched or the contact does not exist."""
        valid = {p.value for p in ProgramType}
        if program_type not in valid:
            msg = f"invalid program_type: {program_type!r}"
            raise ValueError(msg)
        updated = await self._program_type_writer.set_program_type(
            contact_id,
            program_type,
        )
        logger.info(
            "program_type_set" if updated else "program_type_already_set",
            contact_id=contact_id,
            telegram_id=telegram_id,
            program_type=program_type,
            updated=updated,
        )
        return updated
