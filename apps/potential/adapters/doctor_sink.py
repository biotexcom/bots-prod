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
from libs.doctor_link import ClinicianKind, DoctorVerdictKind, VerdictPlanStep
from libs.lab_link import LabLinkProgram

logger = structlog.get_logger(__name__)


class EventCandidateDoctorSink:
    """Insert `doctor_verdict` rows into the girl's event history."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def doctor_verdict(
        self,
        *,
        contact_id: int,
        case_id: int,
        doctor_id: int,
        round_no: int,
        program: LabLinkProgram,
        duty: str,
        kind: DoctorVerdictKind,
        motivation: str,
        reason_code: str,
        evidence_file_ids: list[str],
        evidence_file_nos: list[int],
        plan: list[VerdictPlanStep],
        clinician_id: int,
        clinician_kind: ClinicianKind,
        created_by: int,
    ) -> None:
        """Append the girl's `doctor_verdict` event (append-only; a later verdict
        on the same round is a legal supersede, and both rows stay in history)."""
        payload: dict[str, Any] = {
            "send_id": None,  # not send-scoped; case/round are the keys
            "case_id": case_id,
            "doctor_id": doctor_id,
            "round_no": round_no,
            "program": program,
            "duty": duty,
            "kind": kind.value,
            "motivation": motivation,
            "reason_code": reason_code,
            "evidence_file_ids": evidence_file_ids,
            "evidence_file_nos": evidence_file_nos,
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
                for s in plan
            ],
            "clinician_id": clinician_id,
            "clinician_kind": clinician_kind,
        }
        await self._pool.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            """,
            contact_id,
            EventType.DOCTOR_VERDICT.value,
            payload,
            created_by,
        )
        logger.info(
            "doctor_sink_verdict_written",
            contact_id=contact_id,
            case_id=case_id,
            round_no=round_no,
            kind=kind.value,
        )
