"""compute_analyses — pure event-sourcing fold for the 🧪 Analyses entity (Phase S36).

Processes only analysis-related events: ACTION_SCHEDULED(kind=analysis),
ACTION_EXTENDED on the analysis chain, ANALYSIS_SUBMITTED, ACTION_CANCELLED(no_show).
Returns AnalysesState (one of the four per-stage Track B boxes).

Key differences from the former monolithic Track B fold:
- ANALYSIS_SUBMITTED → CLOSED_SUCCESS (no auto-transition to doctor).
- Reschedule: full_ru/full_uz OVERWRITTEN each time (not accumulated).
- Ignores treatment, verdict, and donor events entirely.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

import structlog

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode, TrackBStageKind
from apps.potential.services.track_state.analysis import EventChain, parse_iso_date

logger = structlog.get_logger(__name__)


def compute_analyses(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> AnalysesState:
    state = AnalysesState()
    chain = EventChain()
    appointment_event_id: int | None = None

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "analysis":
            appointment_event_id = ev.id
            chain.start(ev.id)
            state = AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=parse_iso_date(str(p["appointment_date"])),
                appointment_event_id=ev.id,
                is_retake=bool(p.get("is_retake", False)),
            )
            logger.debug("analyses_scheduled", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.SENT_TO_LAB:
            # 1c §4.6 (plan C17): the brain's lab dispatch activates the stage
            # exactly like ACTION_SCHEDULED(kind=analysis) — same chain anchor,
            # so the transitional 🟢/📅/❌ flows keep chaining untouched. Plus
            # the brain-composed full_ru/full_uz for the sub-card accordion.
            appointment_event_id = ev.id
            chain.start(ev.id)
            state = AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=parse_iso_date(str(p["appointment_date"])),
                appointment_event_id=ev.id,
                is_retake=bool(p.get("is_retake", False)),
                full_ru=str(p.get("full_ru", "")),
                full_uz=str(p.get("full_uz", "")),
            )
            logger.debug(
                "analyses_sent_to_lab", event_id=ev.id, contact_id=ev.contact_id
            )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if not chain.accepts(prev):
                continue
            chain.extend(ev.id)
            state = AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=parse_iso_date(str(p["new_appointment_date"])),
                # Advance the live appointment anchor to the newest event (same
                # convention as compute_doctor_1st/2nd). Dropping it (model
                # default None) left the stage ACTIVE but made the next
                # 🟢/❌/📅 click read appointment_event_id is None and silently
                # no-op once an appointment was rescheduled (prod bug 2026-06-19).
                appointment_event_id=ev.id,
                is_retake=state.is_retake,
                extension_count=state.extension_count + 1,
                full_ru=str(p.get("full_ru", "")),
                full_uz=str(p.get("full_uz", "")),
            )

        elif et == EventType.ANALYSIS_SUBMITTED:
            prev = p.get("previous_event_id")
            if not chain.accepts(prev):
                continue
            chain.reset()
            appointment_event_id = None
            submitted_at = parse_iso_date(str(p["submitted_at"]))
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_SUCCESS,
                appointment_date=state.appointment_date,
                extension_count=state.extension_count,
                is_retake=state.is_retake,
                submitted_at=submitted_at,
                closed_at=submitted_at,
                full_ru=state.full_ru,
                full_uz=state.full_uz,
                closed_event_id=ev.id,
            )
            logger.debug("analyses_submitted", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if rc != ReasonCode.NO_SHOW.value or appointment_event_id is None:
                continue
            chain.reset()
            appointment_event_id = None
            raw_cancel = p.get("cancel_date")
            closed_at = (
                parse_iso_date(str(raw_cancel)) if raw_cancel else ev.created_at.date()
            )
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                appointment_date=state.appointment_date,
                is_retake=state.is_retake,
                closed_at=closed_at,
                closed_reason_code=rc,
                full_ru=str(p.get("full_ru", "")),
                full_uz=str(p.get("full_uz", "")),
                closed_event_id=ev.id,
            )
            logger.debug("analyses_cancelled", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.CONTACT_REJECTED:
            if state.kind == TrackBStageKind.ACTIVE:
                chain.reset()
                appointment_event_id = None
                state = AnalysesState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    appointment_date=state.appointment_date,
                    is_retake=state.is_retake,
                    closed_at=ev.created_at.date(),
                    submitted_at=state.submitted_at,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                    closed_event_id=ev.id,
                )
                logger.debug(
                    "analyses_closed_by_rejection",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

    return state
