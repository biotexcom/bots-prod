"""EventDonorTrySink — the potential-side adapter of the `DonorTrySink` port (ф6).

`record_donor_try_yes` switches a rejected сурмама onto the donor branch: it
flips the program column to `donor`, writes the PROGRAM_SWITCHED event
(`decided_by="doctor"`), and fires the T8 donor-slice forward to doctor 2 with
her doctor-1 rejection reason as the supplement (supervised f&f). «no» never
reaches here — the tool records nothing.
"""

from __future__ import annotations

from typing import Any

import asyncpg
import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ProgramType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.repositories.contact_potential_repo import (
    ContactPotentialRepository,
)
from apps.potential.services.doctor_dispatch import (
    DoctorDispatchService,
    fire_forward,
)
from apps.potential.services.program_age_block import compute_program_age_block
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
    is_donor_rejected,
)
from apps.potential.services.track_state.question_state import (
    compute_question_state,
)
from libs.core.timezone import business_today
from libs.doctor_link import DonorTryPreconditions

logger = structlog.get_logger(__name__)


def _latest_d1_kind(events: list[CandidateEvent]) -> str | None:
    """The kind of the girl's latest surrogate-verdict DOCTOR_VERDICT, or None."""
    kind: str | None = None
    for ev in events:
        if (
            ev.event_type == EventType.DOCTOR_VERDICT
            and ev.payload.get("duty") == "surrogate_verdict"
        ):
            kind = str(ev.payload.get("kind", "")) or None
    return kind


class EventDonorTrySink:
    """Cross the doctor donor-try answer into the girl's event history."""

    __slots__ = ("_dispatch", "_events", "_pool")

    def __init__(self, pool: asyncpg.Pool, dispatch: DoctorDispatchService) -> None:
        self._pool = pool
        self._dispatch = dispatch
        self._events = CandidateEventsRepository(pool)

    async def donor_try_preconditions(self, contact_id: int) -> DonorTryPreconditions:
        """The code-checked facts the donor-try tool re-verifies (§4.1-6)."""
        row = await self._pool.fetchrow(
            "SELECT date_of_birth, age, program_type "
            "FROM call_bot.contacts WHERE id=$1",
            contact_id,
        )
        if row is None:
            return DonorTryPreconditions(
                latest_d1_rejected=False,
                donor_age_gate_open=False,
                effective_program=None,
            )
        events = await self._events.get_for_contact(contact_id)
        effective = compute_effective_program(row["program_type"], events)
        block = compute_program_age_block(
            dob=row["date_of_birth"],
            anketa_age=row["age"],
            effective_program=effective,
            # f9 §4.7: a pre-entry donor deny closes her exactly like a d2
            # reject — the 🥼🥼 button, its popups and the send gate all follow
            # for free through donor_blocked_by="doctor".
            donor_rejected=(
                is_donor_rejected(events)
                or compute_question_state(events).donor_denied_pre_entry
            ),
            today=business_today(),
        )
        # gate open = the girl is young enough AND not globally stopped (mirrors
        # AdvisorCaseHistoryReader.case_brain_facts).
        gate_open = not block.full_stop and not block.donor_blocked
        return DonorTryPreconditions(
            latest_d1_rejected=_latest_d1_kind(events) == "rejected",
            donor_age_gate_open=gate_open,
            effective_program=effective,
        )

    async def record_donor_try_yes(
        self,
        *,
        contact_id: int,
        case_id: int,
        dialog_id: int | None,
        created_by: int,
    ) -> None:
        """Switch the girl to the donor branch + fire the donor-slice forward."""
        prev_program: str | None = await self._pool.fetchval(
            "SELECT program_type FROM call_bot.contacts WHERE id=$1", contact_id
        )
        repo = ContactPotentialRepository(self._pool)
        await repo.set_program_type(contact_id, ProgramType.DONOR.value)
        await self._pool.execute(
            "INSERT INTO call_bot.candidate_events "
            "(contact_id, event_type, payload, created_by) VALUES ($1, $2, $3, $4)",
            contact_id,
            EventType.PROGRAM_SWITCHED.value,
            {
                "program": ProgramType.DONOR.value,
                "prev_program": prev_program,
                "decided_by": "doctor",
                "dialog_id": dialog_id,
                "full_ru": "",
                "full_uz": "",
            },
            created_by,
        )
        # Fire the T8 forward with the doctor-1 REJECT payload — its motivation
        # becomes the supplement doctor 2 reads (§4.6-9 donor-try form).
        payload = await self._latest_d1_reject_payload(contact_id)
        if payload is not None:
            fire_forward(self._dispatch, contact_id=contact_id, verdict_payload=payload)
        else:
            # The program is ALREADY switched to donor, but with no d1 reject on
            # file the forward to doctor 2 cannot fire — and this path has no
            # sweep belt (doctor_dispatch._sweep_forwards covers only the
            # automatic non-reject forward). Surface it at ERROR so the girl is
            # never silently stuck off the doctor-2 board (logging.md §5).
            logger.error(
                "doctor_donor_try_forward_missing_payload",
                contact_id=contact_id,
                case_id=case_id,
            )
        logger.info(
            "doctor_donor_try_recorded",
            contact_id=contact_id,
            case_id=case_id,
            forwarded=payload is not None,
        )

    async def _latest_d1_reject_payload(self, contact_id: int) -> dict[str, Any] | None:
        payload: dict[str, Any] | None = await self._pool.fetchval(
            "SELECT payload FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='doctor_verdict' "
            "AND payload->>'duty'='surrogate_verdict' "
            "AND payload->>'kind'='rejected' ORDER BY id DESC LIMIT 1",
            contact_id,
        )
        return payload
