"""compute_doctor_2nd — 🥼🥼 Doctor 2nd event-sourcing fold (S36).

Only for surrogate_donor program. Activates on ACTION_SCHEDULED(kind=doctor_2nd).
Closes on ANALYSIS_DONOR_RESULT. ACTION_SCHEDULED(kind=analysis) is ignored — S44.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import EventType, TrackBStageKind
from potential.services.track_state.analysis import parse_iso_date

logger = structlog.get_logger(__name__)


def compute_doctor_2nd(
    events: Iterable[CandidateEvent],
    *,
    now: date,
    program_type: str | None = None,
) -> Doctor2ndState:
    if program_type != "surrogate_donor":
        return Doctor2ndState()

    state = Doctor2ndState()
    active_event_id: int | None = None

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "doctor_2nd":
                active_event_id = ev.id
                state = Doctor2ndState(
                    kind=TrackBStageKind.ACTIVE,
                    scheduled_date=parse_iso_date(
                        str(p["scheduled_date"]),
                    ),
                    scheduled_event_id=ev.id,
                )
                logger.debug(
                    "doctor_2nd_scheduled",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

        elif et == EventType.ANALYSIS_DONOR_RESULT:
            prev = p.get("previous_event_id")
            if active_event_id is None or prev != active_event_id:
                continue
            verdict = p.get("verdict")
            closed_at = ev.created_at.date()
            active_event_id = None
            if verdict == "ok":
                state = Doctor2ndState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    scheduled_date=state.scheduled_date,
                    closed_at=closed_at,
                    verdict="ok",
                    donor_verdict_at=closed_at,
                )
                logger.debug(
                    "doctor_2nd_ok",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )
            elif verdict == "rejected":
                state = Doctor2ndState(
                    kind=TrackBStageKind.CLOSED_NEGATIVE,
                    scheduled_date=state.scheduled_date,
                    closed_at=closed_at,
                    verdict="rejected",
                    donor_verdict_at=closed_at,
                    donor_short_ru=str(p.get("short_ru", "")),
                    donor_short_uz=str(p.get("short_uz", "")),
                    donor_full_ru=str(
                        p.get("donor_full_ru", p.get("full_ru", "")),
                    ),
                    donor_full_uz=str(
                        p.get("donor_full_uz", p.get("full_uz", "")),
                    ),
                )
                logger.debug(
                    "doctor_2nd_rejected",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )
            else:
                logger.warning(
                    "doctor_2nd_unknown_verdict_ignored",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                    verdict=verdict,
                )

        elif et == EventType.CONTACT_REJECTED:
            if state.kind == TrackBStageKind.ACTIVE:
                active_event_id = None
                state = Doctor2ndState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    scheduled_date=state.scheduled_date,
                    closed_at=ev.created_at.date(),
                )
                logger.debug(
                    "doctor_2nd_closed_by_rejection",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

    return state
