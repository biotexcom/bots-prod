"""EventCandidateDoctorSink — the potential-side adapter of the reverse
`CandidateDoctorSink` port (ф5 §4.1).

Writes the `doctor_verdict` candidate event (append-only, `$1` params).
Deliberately NO dedup/skip: a second verdict on the same round is a legal
SUPERSEDE — the fold is latest-wins (§4.16-B5), history keeps every verdict
with its attribution.
"""

from __future__ import annotations

from typing import Any

import asyncpg
import structlog

from apps.potential.models.enums import EventType
from apps.potential.services.doctor_dispatch import (
    DoctorDispatchService,
    fire_forward,
)
from libs.doctor_link import DoctorVerdictKind, DoctorVerdictRecord

logger = structlog.get_logger(__name__)


class EventCandidateDoctorSink:
    """Insert `doctor_verdict` rows into the girl's event history."""

    __slots__ = ("_dispatch", "_pool")

    def __init__(self, pool: asyncpg.Pool, dispatch: DoctorDispatchService) -> None:
        self._pool = pool
        self._dispatch = dispatch

    async def doctor_verdict(self, record: DoctorVerdictRecord) -> None:
        """Append the girl's `doctor_verdict` event (append-only; a later verdict
        on the same round is a legal supersede, and both rows stay in history)."""
        payload: dict[str, Any] = {
            "send_id": None,  # not send-scoped; case/round are the keys
            "case_id": record.case_id,
            "doctor_id": record.doctor_id,
            "round_no": record.round_no,
            "program": record.program,
            "duty": record.duty,
            "kind": record.kind.value,
            "motivation": record.motivation,
            "reason_code": record.reason_code,
            "evidence_file_ids": record.evidence_file_ids,
            "evidence_file_nos": record.evidence_file_nos,
            "plan": [
                {
                    "order": s.order,
                    "step": s.step,
                    "text_ru": s.text_ru,
                    "text_uz": s.text_uz,
                    "drug": s.drug,
                    "dose": s.dose,
                    "duration": s.duration,
                    "closing": s.closing,
                }
                for s in record.plan
            ],
            "clinician_id": record.clinician_id,
            "clinician_kind": record.clinician_kind,
        }
        await self._pool.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            """,
            record.contact_id,
            EventType.DOCTOR_VERDICT.value,
            payload,
            record.created_by,
        )
        logger.info(
            "doctor_sink_verdict_written",
            contact_id=record.contact_id,
            case_id=record.case_id,
            round_no=record.round_no,
            kind=record.kind.value,
        )
        # ф6 §4.7: a committed non-reject d1 verdict on a сурмама+донор girl
        # forwards the donor slice to doctor 2 — deterministic code, supervised
        # f&f (the reject→donor-try forward is fired by record_donor_answer, T7).
        if (
            record.duty == "surrogate_verdict"
            and record.program == "surrogate_donor"
            and record.kind is not DoctorVerdictKind.REJECTED
        ):
            fire_forward(
                self._dispatch, contact_id=record.contact_id, verdict_payload=payload
            )
