"""compute_treatment — 🤒 Treatment event-sourcing fold (S36).

ACTION_EXTENDED OVERWRITES full_ru/full_uz (not accumulates).
ACTION_CANCELLED(not_treated) → CLOSED_NEGATIVE; (treatment_completed) →
CLOSED_SUCCESS. Both close branches set closed_at from the explicit payload
date (cancel_date / completion_date), falling back to the event's created_at
only when the key is absent (Bug 9b — pre-Bug-3 events carry no picked date).
ACTION_SCHEDULED(kind=analysis) is ignored — S44 per-stage independence.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode, TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.analysis import parse_iso_date

logger = structlog.get_logger(__name__)

_TREATMENT_COMPLETED: str = ReasonCode.TREATMENT_COMPLETED.value


def compute_treatment(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> TreatmentState:
    state = TreatmentState()
    chain_ids: set[int] = set()
    treatment_event_id: int | None = None

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "treatment":
                treatment_event_id = ev.id
                chain_ids = {ev.id}
                state = TreatmentState(
                    kind=TrackBStageKind.ACTIVE,
                    treatment_end_date=parse_iso_date(
                        str(p["end_date"]),
                    ),
                    scheduled_event_id=ev.id,
                    full_ru=str(p.get("full_ru", "") or p.get("short_ru", "")),
                    full_uz=str(p.get("full_uz", "") or p.get("short_uz", "")),
                )
                logger.debug(
                    "treatment_scheduled",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev not in chain_ids:
                continue
            chain_ids.add(ev.id)
            state = TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=parse_iso_date(
                    str(p["new_end_date"]),
                ),
                scheduled_event_id=state.scheduled_event_id,
                extension_count=state.extension_count + 1,
                full_ru=(
                    str(p.get("full_ru", "") or p.get("short_ru", "")) or state.full_ru
                ),
                full_uz=(
                    str(p.get("full_uz", "") or p.get("short_uz", "")) or state.full_uz
                ),
            )

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if treatment_event_id is None:
                continue
            if rc == ReasonCode.NOT_TREATED.value:
                chain_ids = set()
                treatment_event_id = None
                raw_cancel = p.get("cancel_date")
                closed_at = (
                    parse_iso_date(str(raw_cancel))
                    if raw_cancel
                    else ev.created_at.date()
                )
                state = TreatmentState(
                    kind=TrackBStageKind.CLOSED_NEGATIVE,
                    treatment_end_date=state.treatment_end_date,
                    closed_at=closed_at,
                    closed_reason_code=rc,
                    full_ru=str(p.get("full_ru", "")),
                    full_uz=str(p.get("full_uz", "")),
                    closed_event_id=ev.id,
                )
                logger.debug(
                    "treatment_cancelled",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )
            elif rc == _TREATMENT_COMPLETED:
                chain_ids = set()
                treatment_event_id = None
                raw_completion = p.get("completion_date")
                closed_at = (
                    parse_iso_date(str(raw_completion))
                    if raw_completion
                    else ev.created_at.date()
                )
                state = TreatmentState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    treatment_end_date=state.treatment_end_date,
                    closed_at=closed_at,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                    closed_event_id=ev.id,
                )
                logger.debug(
                    "treatment_completed",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

    return state
