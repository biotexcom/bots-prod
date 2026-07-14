"""compute_doctor_2nd — 🥼🥼 Doctor 2nd event-sourcing fold (S36).

NOT program-gated: the fold activates on ACTION_SCHEDULED(kind=doctor_2nd) for
ANY program — a pure «Донор» exposes the 🥼🥼 flow exactly like a surrogate+donor
(smart-normalizer Part B / P4). ACTION_EXTENDED reschedules on the chain (head
moves to the newest event). Closes on ANALYSIS_DONOR_RESULT whose
previous_event_id is ANY id in the schedule chain; a CONTACT_REJECTED while
ACTIVE force-closes to CLOSED_SUCCESS and resets the chain.
ACTION_SCHEDULED(kind=analysis) is ignored — S44.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.analysis import EventChain, parse_iso_date
from apps.potential.services.track_state.doctor_dispatch_fold import send_id_int
from libs.core.timezone import TASHKENT

logger = structlog.get_logger(__name__)


def compute_doctor_2nd(  # noqa: C901
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> Doctor2ndState:
    state = Doctor2ndState()
    chain = EventChain()

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "doctor_2nd":
                chain.start(ev.id)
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

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if not chain.accepts(prev):
                continue
            chain.extend(ev.id)
            state = Doctor2ndState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=parse_iso_date(str(p["new_scheduled_date"])),
                # Head moves so fresh verdict flows (which read
                # card.doctor_2nd.scheduled_event_id) chain to the newest event.
                scheduled_event_id=ev.id,
                extension_count=state.extension_count + 1,
                full_ru=str(p.get("full_ru", "")),
                full_uz=str(p.get("full_uz", "")),
            )
            logger.debug(
                "doctor_2nd_rescheduled", event_id=ev.id, contact_id=ev.contact_id
            )

        elif et == EventType.ANALYSIS_DONOR_RESULT:
            prev = p.get("previous_event_id")
            if not chain.accepts(prev):
                continue
            verdict = p.get("verdict")
            closed_at = ev.created_at.date()
            chain.reset()
            if verdict == "ok":
                state = Doctor2ndState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    scheduled_date=state.scheduled_date,
                    closed_at=closed_at,
                    verdict="ok",
                    donor_verdict_at=closed_at,
                    closed_event_id=ev.id,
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
                    donor_full_ru=str(
                        p.get("donor_full_ru", p.get("full_ru", "")),
                    ),
                    donor_full_uz=str(
                        p.get("donor_full_uz", p.get("full_uz", "")),
                    ),
                    closed_event_id=ev.id,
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
                chain.reset()
                state = Doctor2ndState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    scheduled_date=state.scheduled_date,
                    closed_at=ev.created_at.date(),
                    closed_event_id=ev.id,
                )
                logger.debug(
                    "doctor_2nd_closed_by_rejection",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

        elif et == EventType.SENT_TO_DOCTOR:
            # ф4: the conveyor dispatch to doctor 2 (донорская часть).
            if p.get("duty") != "donor_verdict":
                continue
            chain.reset()
            state = Doctor2ndState(
                kind=TrackBStageKind.ACTIVE,
                sent_on=ev.created_at.astimezone(TASHKENT).date(),
                awaiting_conclusion=True,
                send_id=send_id_int(p),
            )
            logger.debug(
                "doctor_2nd_dispatched", event_id=ev.id, contact_id=ev.contact_id
            )

    return state
