"""tests/potential/services/track_state/test_fold.py"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.fold import (
    compute_pending_identity,
    fold_card_states,
)


def _ev(eid: int, etype: EventType, payload: dict[str, object]) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 5, 18, tzinfo=UTC),
        created_by=1,
    )


def test_pending_identity_cleared_by_identity_refuted() -> None:
    events = [
        _ev(1, EventType.IDENTITY_CHECK_PENDING, {"other_contact_id": 55}),
        _ev(2, EventType.IDENTITY_REFUTED, {"other_contact_id": 55}),
    ]
    assert compute_pending_identity(events) is None


def test_pending_identity_survives_refuted_for_other_pair() -> None:
    events = [
        _ev(1, EventType.IDENTITY_CHECK_PENDING, {"other_contact_id": 55}),
        _ev(2, EventType.IDENTITY_REFUTED, {"other_contact_id": 99}),
    ]
    assert compute_pending_identity(events) is not None


def test_fold_exposes_per_stage_doctor_2nd() -> None:
    # P4 (smart-normalizer): the doctor-2nd fold is NOT program-gated — a
    # scheduled 🥼🥼 visit activates regardless of the program type (a pure
    # «Донор» exposes the flow exactly like a surrogate+donor).
    events = [
        _ev(
            669,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-05-18"},
        )
    ]
    f = fold_card_states(events, now=date(2026, 6, 5))
    assert isinstance(f.doctor_2nd, Doctor2ndState)
    assert f.doctor_2nd.kind == TrackBStageKind.ACTIVE
    assert f.doctor_2nd.scheduled_date == date(2026, 5, 18)
    # per-stage boxes are present for analyses/doctor_1st/treatment too
    assert (
        f.analyses is not None and f.doctor_1st is not None and f.treatment is not None
    )
