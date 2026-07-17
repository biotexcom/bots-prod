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
from apps.potential.repositories.contact_potential_repo import (
    ContactPotentialRepository,
)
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

    async def repeat_entry_decision(  # noqa: PLR0913 — plan-pinned seam signature
        self,
        *,
        contact_id: int,
        case_id: int,
        round_no: int,
        answer: str,
        when_date: str | None,
        note: str | None,
        clinician_id: int,
        clinician_kind: str,
        created_by: int,
        dialog_id: int | None,
    ) -> int:
        """f7 §4.6: append the girl's repeat-entry ruling. Readers registered
        MINIMALLY this phase (advisor HISTORY only); the manager-CARD render
        is f9; folds deliberately no-op on it."""
        event_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            EventType.REPEAT_ENTRY_DECISION.value,
            {
                "answer": answer,
                "when_date": when_date,
                "note": note,
                "case_id": case_id,
                "round_no": round_no,
                "clinician_id": clinician_id,
                "clinician_kind": clinician_kind,
                "dialog_id": dialog_id,
            },
            created_by,
        )
        logger.info(
            "doctor_sink_repeat_entry_written",
            contact_id=contact_id,
            case_id=case_id,
            answer=answer,
            clinician_kind=clinician_kind,
        )
        return event_id

    async def doctor_message(  # noqa: PLR0913 — plan-pinned seam signature
        self,
        *,
        contact_id: int,
        recipient: str,
        case_id: int,
        doctor_id: int,
        text_ru: str,
        text_uz: str,
        sender_name: str,
        file_ids: list[str],
        topic_message_id: int,
        group_key: int,
        answers_event_id: int | None,
        dialog_id: int | None,
        created_by: int,
    ) -> int:
        """f7 §4.10/§4.12: one delivered relay = one event. The m-anchor
        (`answers_event_id`) resolves to the answered question's
        `topic_message_id` HERE — the adapter owns the events table
        (Clarify 2)."""
        answers_topic_message_id: int | None = None
        if answers_event_id is not None:
            row = await self._pool.fetchrow(
                "SELECT payload FROM call_bot.candidate_events WHERE id=$1",
                answers_event_id,
            )
            if row is not None:
                raw = row["payload"].get("topic_message_id")
                answers_topic_message_id = int(raw) if raw is not None else None
        event_type = (
            EventType.DOCTOR_MESSAGE
            if recipient == "manager"
            else EventType.LAB_MESSAGE
        )
        payload: dict[str, Any] = {
            "direction": "doctor",
            "section": "doctor" if recipient == "manager" else "analyses",
            "case_id": case_id,
            "doctor_id": doctor_id,
            "text_ru": text_ru,
            "text_uz": text_uz,
            "sender_name": sender_name,
            "file_ids": file_ids,
            "topic_message_id": topic_message_id,
            "group_key": group_key,
            "answers_topic_message_id": answers_topic_message_id,
            "dialog_id": dialog_id,
        }
        # f8a §4.6 belt-and-braces: one relay = one event even if a retry slips
        # past the executor's marker (a killed press between the insert and the
        # marker write). The (event_type, group_key) pair is the natural key.
        existing = await self._pool.fetchval(
            "SELECT id FROM call_bot.candidate_events"
            " WHERE event_type = $1 AND payload->>'group_key' = $2",
            event_type.value,
            str(group_key),
        )
        if existing is not None:
            logger.warning(
                "doctor_sink_message_duplicate_skipped",
                contact_id=contact_id,
                group_key=group_key,
                event_id=existing,
            )
            return int(existing)
        event_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            event_type.value,
            payload,
            created_by,
        )
        logger.info(
            "doctor_sink_message_written",
            contact_id=contact_id,
            case_id=case_id,
            recipient=recipient,
            group_key=group_key,
        )
        return event_id

    async def program_switched_by_doctor(
        self,
        *,
        contact_id: int,
        program: str,
        prev_program: str | None,
        motivation: str,
        created_by: int,
        dialog_id: int | None,
    ) -> int:
        """f7 §4.6: the doctor-decided program switch — flips the contact's
        program (the donor_try_sink precedent) and writes the EXISTING
        `program_switched` event with decided_by='doctor' + the additive
        `motivation` key (database.md §20)."""
        await ContactPotentialRepository(self._pool).set_program_type(
            contact_id, program
        )
        event_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id,
            EventType.PROGRAM_SWITCHED.value,
            {
                "program": program,
                "prev_program": prev_program,
                "decided_by": "doctor",
                "motivation": motivation,
                "dialog_id": dialog_id,
                "full_ru": "",
                "full_uz": "",
            },
            created_by,
        )
        logger.info(
            "doctor_sink_program_switch_written",
            contact_id=contact_id,
            program=program,
            prev_program=prev_program,
        )
        return event_id
