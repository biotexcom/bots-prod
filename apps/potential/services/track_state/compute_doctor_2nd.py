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
from typing import Any

import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.analysis import EventChain, parse_iso_date
from apps.potential.services.track_state.doctor_dispatch_fold import send_id_int
from libs.core.timezone import TASHKENT

logger = structlog.get_logger(__name__)


def _apply_donor_result(
    ev: CandidateEvent, p: dict[str, Any], state: Doctor2ndState
) -> Doctor2ndState:
    """The ANALYSIS_DONOR_RESULT verdict fold (chain already accepted + reset)."""
    verdict = p.get("verdict")
    closed_at = ev.created_at.date()
    if verdict == "ok":
        logger.debug("doctor_2nd_ok", event_id=ev.id, contact_id=ev.contact_id)
        return Doctor2ndState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            scheduled_date=state.scheduled_date,
            closed_at=closed_at,
            verdict="ok",
            donor_verdict_at=closed_at,
            closed_event_id=ev.id,
        )
    if verdict == "rejected":
        logger.debug("doctor_2nd_rejected", event_id=ev.id, contact_id=ev.contact_id)
        return Doctor2ndState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            scheduled_date=state.scheduled_date,
            closed_at=closed_at,
            verdict="rejected",
            donor_verdict_at=closed_at,
            donor_full_ru=str(p.get("donor_full_ru", p.get("full_ru", ""))),
            donor_full_uz=str(p.get("donor_full_uz", p.get("full_uz", ""))),
            closed_event_id=ev.id,
        )
    logger.warning(
        "doctor_2nd_unknown_verdict_ignored",
        event_id=ev.id,
        contact_id=ev.contact_id,
        verdict=verdict,
    )
    return state


def _apply_dispatch(ev: CandidateEvent, p: dict[str, Any]) -> Doctor2ndState:
    """ф4: the conveyor dispatch — the blue «ждём заключение» wait opens."""
    logger.debug("doctor_2nd_dispatched", event_id=ev.id, contact_id=ev.contact_id)
    return Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        sent_on=ev.created_at.astimezone(TASHKENT).date(),
        awaiting_conclusion=True,
        send_id=send_id_int(p),
    )


def _apply_doctor_verdict(
    ev: CandidateEvent, p: dict[str, Any]
) -> Doctor2ndState | None:
    """ф5: the conveyor verdict closes the blue wait — latest-wins (§4.16-B5).
    None = an unknown kind, ignored loudly (the wait stays)."""
    kind_val = str(p.get("kind", ""))
    # fix-4 F2-67 — see the twin guard in `compute_doctor_1st`: raw strings,
    # invisible to mypy, drift-locked by the fold test instead.
    if kind_val not in ("approved", "preliminary_approved", "cure_first", "rejected"):
        # ERROR, not WARNING: an unrecognized kind means the girl's blue «ждём
        # заключение» wait NEVER closes — the manager stares at a stuck card and
        # nobody is told. WARNING does not reach the error topic
        # (error-handling.md §3), so «ignored loudly» was not loud at all.
        logger.error(
            "doctor_2nd_unknown_verdict_ignored",
            event_id=ev.id,
            contact_id=ev.contact_id,
            verdict=kind_val,
        )
        return None
    logger.debug("doctor_2nd_verdict", event_id=ev.id, contact_id=ev.contact_id)
    # ф6 §4.2/Clarify-13: a conveyor donor reject carries the motivation into
    # donor_full_ru for the CLOSED_NEGATIVE expandable. Change 16 (2026-07-29):
    # the `🔴 ` prefix is GONE — the render opens that accordion with the bold
    # «Не подходит» label, and the line already carries the red circle.
    motivation = str(p.get("motivation", ""))
    return Doctor2ndState(
        kind=(
            TrackBStageKind.CLOSED_NEGATIVE
            if kind_val == "rejected"
            else TrackBStageKind.CLOSED_SUCCESS
        ),
        closed_at=ev.created_at.astimezone(TASHKENT).date(),
        verdict=kind_val,
        donor_full_ru=motivation if kind_val == "rejected" else "",
        closed_event_id=ev.id,
        # fix-4 F2-59 §2/§3 — the doctor-1 twin's read, same contract.
        composed_ru=str(p.get("composed_ru", "")),
        composed_uz=str(p.get("composed_uz", "")),
    )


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
            if chain.accepts(p.get("previous_event_id")):
                chain.reset()
                state = _apply_donor_result(ev, p, state)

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

        elif et == EventType.SENT_TO_DOCTOR and p.get("duty") == "donor_verdict":
            chain.reset()
            state = _apply_dispatch(ev, p)

        elif et == EventType.DOCTOR_VERDICT and p.get("duty") == "donor_verdict":
            closed = _apply_doctor_verdict(ev, p)
            if closed is not None:
                chain.reset()
                state = closed

    return state
