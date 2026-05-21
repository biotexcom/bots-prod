"""compute_doctor_1st — 🥼 Doctor 1st event-sourcing fold (S36).

Activates on ACTION_SCHEDULED(kind=doctor_1st). Closes on ANALYSIS_RESULT.
ACTION_SCHEDULED(kind=analysis) resets the whole cycle to EMPTY.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import EventType, TrackBStageKind
from potential.services.track_state.analysis import parse_iso_date

logger = structlog.get_logger(__name__)


def compute_doctor_1st(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> Doctor1stState:
    state = Doctor1stState()
    active_event_id: int | None = None

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "analysis":
                state = Doctor1stState()
                active_event_id = None
            elif kind == "doctor_1st":
                active_event_id = ev.id
                state = Doctor1stState(
                    kind=TrackBStageKind.ACTIVE,
                    scheduled_date=parse_iso_date(str(p["scheduled_date"])),
                    scheduled_event_id=ev.id,
                )
                logger.debug(
                    "doctor_1st_scheduled",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

        elif et == EventType.ANALYSIS_RESULT:
            prev = p.get("previous_event_id")
            if active_event_id is None or prev != active_event_id:
                continue
            verdict = p.get("verdict")
            closed_at = ev.created_at.date()
            active_event_id = None
            if verdict == "rejected":
                state = Doctor1stState(
                    kind=TrackBStageKind.CLOSED_NEGATIVE,
                    scheduled_date=state.scheduled_date,
                    closed_at=closed_at,
                    verdict="rejected",
                    full_ru=str(p.get("full_ru", "")),
                    full_uz=str(p.get("full_uz", "")),
                )
                logger.debug(
                    "doctor_1st_rejected",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )
            elif verdict in ("ok", "treatment_needed"):
                state = Doctor1stState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    scheduled_date=state.scheduled_date,
                    closed_at=closed_at,
                    verdict=verdict,
                )
                logger.debug(
                    "doctor_1st_verdict",
                    event_id=ev.id,
                    verdict=verdict,
                    contact_id=ev.contact_id,
                )
            else:
                logger.warning(
                    "doctor_1st_unknown_verdict_ignored",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                    verdict=verdict,
                )

    return state
