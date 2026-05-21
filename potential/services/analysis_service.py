"""AnalysisService -- Track B event-write orchestration.

Each method takes primitives (no Telegram types). Builds the event payload
per `db-schema.md` + `analyses-flow.md`, calls `EventWriter` (single append)
or `EventBulkWriter.append_many` (atomic 2-event transaction).

Card refresh is the handler's job -- the service stays Telegram-free so it
can be unit-tested with two AsyncMocks (writer + bulk).

The class deliberately groups 9 methods on one domain (Track B event-write
orchestration). Single responsibility, stateless pool-wrapper, zero shared
mutable state. Justified above the patterns.md §9 7-method threshold by the
domain's proportional complexity (analysis + treatment + verdict = 3 sub-
aggregates; S4 PeriodService had 6 methods for 2 sub-aggregates).

Event ordering: record_verdict_treatment + record_verdict_rejected use
EventBulkWriter.append_many(events_in_order) -- the list-order MUST be
preserved by the repository (created_at ties broken by serial id, monotonic
within one transaction). compute_track_b folds in (created_at, id) order,
so swapping the result and the follow-up event would corrupt state.

Timezone contract: callers MUST pass `business_today()` (or a business-tz
date derived from user input) for date parameters. The service blindly
isoformats provided dates; passing UTC dates will drift day-count math.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

import structlog

from potential.models.card_data import PotentialCardData
from potential.models.enums import (
    EventType,
    ProgramType,
    ReasonCode,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.period_enums import CokeKind, PeriodKind
from potential.repositories.protocols import (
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

    async def save_analyses_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        appointment_date: date,
        is_retake: bool,
        previous_treatment_event_id: int | None = None,
    ) -> int:
        payload: dict[str, Any] = {
            "kind": "analysis",
            "appointment_date": appointment_date.isoformat(),
            "is_retake": is_retake,
        }
        if is_retake and previous_treatment_event_id is not None:
            payload["previous_treatment_event_id"] = previous_treatment_event_id
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_SCHEDULED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "analyses_appointment_saved",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            is_retake=is_retake,
        )
        return eid

    async def reschedule_analyses(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_appointment_date: date,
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
                "new_appointment_date": new_appointment_date.isoformat(),
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru,
                "full_uz": full_uz,
            },
            created_by=telegram_id,
        )
        logger.info(
            "analyses_rescheduled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def reschedule_result_date(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_result_date: date,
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
                "new_result_date": new_result_date.isoformat(),
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru,
                "full_uz": full_uz,
            },
            created_by=telegram_id,
        )
        logger.info(
            "analyses_result_rescheduled",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def mark_analysis_submitted(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        submitted_at: date,
        result_date: date | None = None,
    ) -> int:
        payload: dict[str, object] = {
            "previous_event_id": previous_event_id,
            "submitted_at": submitted_at.isoformat(),
        }
        if result_date is not None:
            payload["result_date"] = result_date.isoformat()
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ANALYSIS_SUBMITTED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "analysis_submitted_marked",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        cancel_date: date,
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
                "reason_code": ReasonCode.NO_SHOW.value,
                "cancel_date": cancel_date.isoformat(),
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
            "analyses_cancelled_no_show",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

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
                "reason_code": "treatment_completed",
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

    async def record_verdict_ok(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        verdict_date: date | None = None,
    ) -> int:
        payload: dict[str, object] = {
            "previous_event_id": previous_event_id,
            "verdict": "ok",
        }
        if verdict_date is not None:
            payload["verdict_date"] = verdict_date.isoformat()
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ANALYSIS_RESULT,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "analysis_verdict_ok_recorded",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def record_verdict_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_analysis_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        treatment_end_date: date,
        full_ru: str = "",
        full_uz: str = "",
    ) -> tuple[int, int]:
        # ANALYSIS_RESULT MUST come BEFORE ACTION_SCHEDULED(treatment) --
        # compute_track_b reads result first to enable TREATMENT_ACTIVE transition.
        ids = await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ANALYSIS_RESULT.value,
                    "payload": {
                        "previous_event_id": previous_analysis_event_id,
                        "verdict": "treatment_needed",
                        "short_ru": short_ru,
                        "short_uz": short_uz,
                        "full_ru": full_ru or short_ru,
                        "full_uz": full_uz or short_uz,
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
                        "short_ru": short_ru,
                        "short_uz": short_uz,
                        "full_ru": full_ru or short_ru,
                        "full_uz": full_uz or short_uz,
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

    async def record_verdict_rejected(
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
    ) -> tuple[int, int]:
        # ANALYSIS_RESULT MUST come BEFORE CONTACT_REJECTED -- compute_card_mode
        # observes CONTACT_REJECTED to flip into Mode 3, after the verdict closes
        # the analysis cycle.
        ids = await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ANALYSIS_RESULT.value,
                    "payload": {
                        "previous_event_id": previous_event_id,
                        "verdict": "rejected",
                        "short_ru": short_ru,
                        "short_uz": short_uz,
                        "full_ru": full_ru or short_ru,
                        "full_uz": full_uz or short_uz,
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
                {
                    "contact_id": contact_id,
                    "event_type": EventType.CONTACT_REJECTED.value,
                    "payload": {
                        "reason_code": ReasonCode.DOCTOR_REJECT.value,
                        "short_ru": short_ru,
                        "short_uz": short_uz,
                        "full_ru": full_ru or short_ru,
                        "full_uz": full_uz or short_uz,
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
            ],
        )
        logger.info(
            "analysis_verdict_rejected_recorded",
            contact_id=contact_id,
            telegram_id=telegram_id,
            result_id=ids[0],
            rejection_id=ids[1],
        )
        return ids[0], ids[1]

    async def prolong_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        new_end_date: date,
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
                "full_ru": full_ru or short_ru,
                "full_uz": full_uz or short_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info(
            "treatment_prolonged",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def reschedule_treatment(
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
            "treatment_rescheduled",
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
                "reason_code": ReasonCode.NOT_TREATED.value,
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
            "treatment_cancelled_not_treated",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def record_donor_verdict(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        verdict: Literal["ok", "rejected"],
        donor_expected_at: date,
        short_ru: str = "",
        short_uz: str = "",
        original_lang: str = "",
        normalized_by_llm: bool = False,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        payload: dict[str, Any] = {
            "previous_event_id": previous_event_id,
            "verdict": verdict,
            "donor_expected_at": donor_expected_at.isoformat(),
        }
        if verdict == "rejected":
            payload.update(
                short_ru=short_ru,
                short_uz=short_uz,
                full_ru=full_ru or short_ru,
                full_uz=full_uz or short_uz,
                original_lang=original_lang,
                normalized_by_llm=normalized_by_llm,
            )
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ANALYSIS_DONOR_RESULT,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "donor_verdict_recorded",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            verdict=verdict,
        )
        return eid

    async def save_doctor_1st_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        scheduled_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_SCHEDULED,
            payload={
                "kind": "doctor_1st",
                "scheduled_date": scheduled_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "doctor_1st_appointment_saved",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def save_doctor_2nd_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        scheduled_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_SCHEDULED,
            payload={
                "kind": "doctor_2nd",
                "scheduled_date": scheduled_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "doctor_2nd_appointment_saved",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid

    async def global_stop_on_doctor_rejection(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        rejection_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str,
        full_uz: str,
        doctor_event_id: int,
        card: PotentialCardData,
    ) -> list[int]:
        events: list[dict[str, Any]] = [
            {
                "contact_id": contact_id,
                "event_type": EventType.ANALYSIS_RESULT.value,
                "payload": {
                    "previous_event_id": doctor_event_id,
                    "verdict": "rejected",
                    "rejection_date": rejection_date.isoformat(),
                    "short_ru": short_ru,
                    "short_uz": short_uz,
                    "full_ru": full_ru or short_ru,
                    "full_uz": full_uz or short_uz,
                },
                "created_by": telegram_id,
            },
            {
                "contact_id": contact_id,
                "event_type": EventType.CONTACT_REJECTED.value,
                "payload": {
                    "reason_code": ReasonCode.DOCTOR_REJECT.value,
                    "rejection_date": rejection_date.isoformat(),
                    "short_ru": short_ru,
                    "short_uz": short_uz,
                    "full_ru": full_ru or short_ru,
                    "full_uz": full_uz or short_uz,
                },
                "created_by": telegram_id,
            },
        ]
        rd = rejection_date.isoformat()
        if card.period.kind == PeriodKind.WAITING:
            events.append(
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ACTION_CANCELLED.value,
                    "payload": {
                        "reason_code": ReasonCode.PERIOD_CANCELLED.value,
                        "cancel_date": rd,
                        "full_ru": card.period.full_ru,
                        "full_uz": card.period.full_uz,
                    },
                    "created_by": telegram_id,
                }
            )
        if card.coke.kind == CokeKind.ACTIVE:
            events.append(
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ACTION_CANCELLED.value,
                    "payload": {
                        "reason_code": ReasonCode.STOPPED_COKE.value,
                        "stop_date": rd,
                        "full_ru": card.coke.full_ru,
                        "full_uz": card.coke.full_uz,
                    },
                    "created_by": telegram_id,
                }
            )
        if card.treatment.kind == TrackBStageKind.ACTIVE:
            events.append(
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ACTION_CANCELLED.value,
                    "payload": {
                        "reason_code": "treatment_completed",
                        "completion_date": rd,
                    },
                    "created_by": telegram_id,
                }
            )
        if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
            events.append(
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ACTION_CANCELLED.value,
                    "payload": {
                        "reason_code": ReasonCode.OTHER_CANCELLED.value,
                        "cancel_date": rd,
                        "full_ru": card.track_c.full_ru,
                        "full_uz": card.track_c.full_uz,
                    },
                    "created_by": telegram_id,
                }
            )
        if card.track_d.dif_phase == "rescheduled":
            events.append(
                {
                    "contact_id": contact_id,
                    "event_type": EventType.DIF_SKIPPED.value,
                    "payload": {
                        "skip_date": rd,
                        "full_ru": card.track_d.dif_full_ru,
                        "full_uz": card.track_d.dif_full_uz,
                    },
                    "created_by": telegram_id,
                }
            )
        if card.track_d.flight_phase == "rescheduled":
            events.append(
                {
                    "contact_id": contact_id,
                    "event_type": EventType.NOT_FLOWN.value,
                    "payload": {
                        "not_flown_date": rd,
                        "full_ru": card.track_d.flight_full_ru,
                        "full_uz": card.track_d.flight_full_uz,
                    },
                    "created_by": telegram_id,
                }
            )
        ids = await self._bulk.append_many(events)
        logger.info(
            "global_stop_on_doctor_rejection",
            contact_id=contact_id,
            telegram_id=telegram_id,
            total_events=len(ids),
            force_closed_tracks=len(ids) - 2,
        )
        return ids

    async def set_program_type(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        program_type: str,
    ) -> bool:
        """Upsert program_type. Returns True if the column changed,
        False if already the same value."""
        valid = {ProgramType.SURROGATE.value, ProgramType.SURROGATE_DONOR.value}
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
