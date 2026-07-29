"""compute_doctor_1st — 🥼 Doctor 1st event-sourcing fold (S36).

Activates on ACTION_SCHEDULED(kind=doctor_1st). ACTION_EXTENDED reschedules on
the chain (head moves to the newest event). Closes on ANALYSIS_RESULT whose
previous_event_id is ANY id in the schedule chain. ACTION_SCHEDULED
(kind=analysis) is ignored — S44 per-stage independence.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.analysis import EventChain, parse_iso_date
from apps.potential.services.track_state.doctor_dispatch_fold import send_id_int
from apps.potential.services.track_state.reason_flags import (
    reason_is_important,
)
from libs.core.timezone import TASHKENT

logger = structlog.get_logger(__name__)


def _apply_analysis_result(
    ev: CandidateEvent, p: dict[str, Any], state: Doctor1stState
) -> Doctor1stState:
    """The ANALYSIS_RESULT verdict fold (chain already accepted + reset)."""
    verdict = p.get("verdict")
    closed_at = ev.created_at.date()
    if verdict == "rejected":
        logger.debug("doctor_1st_rejected", event_id=ev.id, contact_id=ev.contact_id)
        return Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            scheduled_date=state.scheduled_date,
            closed_at=closed_at,
            verdict="rejected",
            full_ru=str(p.get("full_ru", "")),
            reason_important=reason_is_important(p),
            full_uz=str(p.get("full_uz", "")),
            closed_event_id=ev.id,
        )
    if verdict in ("ok", "treatment_needed"):
        logger.debug(
            "doctor_1st_verdict",
            event_id=ev.id,
            verdict=verdict,
            contact_id=ev.contact_id,
        )
        return Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            scheduled_date=state.scheduled_date,
            closed_at=closed_at,
            verdict=verdict,
            closed_event_id=ev.id,
        )
    logger.warning(
        "doctor_1st_unknown_verdict_ignored",
        event_id=ev.id,
        contact_id=ev.contact_id,
        verdict=verdict,
    )
    return state


def _apply_scheduled(ev: CandidateEvent, p: dict[str, Any]) -> Doctor1stState:
    """The manual doctor-1st appointment (legacy path)."""
    logger.debug("doctor_1st_scheduled", event_id=ev.id, contact_id=ev.contact_id)
    return Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=parse_iso_date(str(p["scheduled_date"])),
        scheduled_event_id=ev.id,
    )


def _apply_extended(
    ev: CandidateEvent, p: dict[str, Any], state: Doctor1stState
) -> Doctor1stState:
    """A reschedule on the chain — the head moves to the newest event so fresh
    verdict flows chain to it."""
    logger.debug("doctor_1st_rescheduled", event_id=ev.id, contact_id=ev.contact_id)
    return Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=parse_iso_date(str(p["new_scheduled_date"])),
        scheduled_event_id=ev.id,
        extension_count=state.extension_count + 1,
        full_ru=str(p.get("full_ru", "")),
        reason_important=reason_is_important(p),
        full_uz=str(p.get("full_uz", "")),
    )


def _apply_dispatch(ev: CandidateEvent, p: dict[str, Any]) -> Doctor1stState:
    """ф4: the conveyor dispatch — the blue «ждём заключение» wait opens."""
    logger.debug("doctor_1st_dispatched", event_id=ev.id, contact_id=ev.contact_id)
    return Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        sent_on=ev.created_at.astimezone(TASHKENT).date(),
        awaiting_conclusion=True,
        send_id=send_id_int(p),
    )


def _apply_doctor_verdict(
    ev: CandidateEvent, p: dict[str, Any]
) -> Doctor1stState | None:
    """ф5: the conveyor verdict closes the blue wait — latest-wins (§4.16-B5).
    None = an unknown kind, ignored loudly (the wait stays)."""
    kind_val = str(p.get("kind", ""))
    # fix-4 F2-67: `preliminary_approved` joined the vocabulary. This tuple is
    # RAW STRINGS — mypy cannot see it, so a new kind passes type-checking and
    # then lands here at runtime. `test_every_verdict_kind_is_known_to_both_folds`
    # is what makes the next one visible.
    if kind_val not in ("approved", "preliminary_approved", "cure_first", "rejected"):
        # ERROR, not WARNING: an unrecognized kind means the girl's blue «ждём
        # заключение» wait NEVER closes — the manager stares at a stuck card and
        # nobody is told. WARNING does not reach the error topic
        # (error-handling.md §3), so «ignored loudly» was not loud at all.
        logger.error(
            "doctor_1st_unknown_verdict_ignored",
            event_id=ev.id,
            contact_id=ev.contact_id,
            verdict=kind_val,
        )
        return None
    logger.debug("doctor_1st_verdict", event_id=ev.id, contact_id=ev.contact_id)
    # ф6 §4.2/Clarify-13: a conveyor reject carries the doctor's motivation into
    # full_ru so the card's CLOSED_NEGATIVE expandable shows the reason.
    # Change 16 (2026-07-29): the `🔴 ` prefix is GONE — the render now opens that
    # accordion with the bold «Не подходит» label like every other outcome, and the
    # line itself already carries the red circle. full_uz stays empty (doctor wrote RU).
    motivation = str(p.get("motivation", ""))
    return Doctor1stState(
        kind=(
            TrackBStageKind.CLOSED_NEGATIVE
            if kind_val == "rejected"
            else TrackBStageKind.CLOSED_SUCCESS
        ),
        closed_at=ev.created_at.astimezone(TASHKENT).date(),
        verdict=kind_val,
        full_ru=motivation if kind_val == "rejected" else "",
        closed_event_id=ev.id,
        # fix-4 F2-59 §2/§3: the brain's live summary rides the event; a legacy
        # verdict has none and renders exactly as it does today.
        composed_ru=str(p.get("composed_ru", "")),
        composed_uz=str(p.get("composed_uz", "")),
    )


def compute_doctor_1st(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> Doctor1stState:
    state = Doctor1stState()
    chain = EventChain()

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "doctor_1st":
            chain.start(ev.id)
            state = _apply_scheduled(ev, p)

        elif et == EventType.ACTION_EXTENDED:
            if not chain.accepts(p.get("previous_event_id")):
                continue
            chain.extend(ev.id)
            state = _apply_extended(ev, p, state)

        elif et == EventType.ANALYSIS_RESULT:
            if chain.accepts(p.get("previous_event_id")):
                chain.reset()
                state = _apply_analysis_result(ev, p, state)

        elif et == EventType.SENT_TO_DOCTOR and p.get("duty") == "surrogate_verdict":
            chain.reset()
            state = _apply_dispatch(ev, p)

        elif et == EventType.DOCTOR_VERDICT and p.get("duty") == "surrogate_verdict":
            closed = _apply_doctor_verdict(ev, p)
            if closed is not None:
                chain.reset()
                state = closed

    return state
