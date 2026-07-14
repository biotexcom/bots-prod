"""§4.4-4 invariant: a surrogate+donor dispatch routes to doctor 1 ONLY in ф4, so
at most ONE doctor stage waits for a conclusion at a time (no two blue lines)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from apps.potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd

_NOW = date(2026, 7, 20)


def _sent(duty: str) -> CandidateEvent:
    return CandidateEvent(
        id=1, contact_id=100, event_type=EventType.SENT_TO_DOCTOR,
        payload={"duty": duty, "send_id": 5},
        created_at=datetime(2026, 7, 14, tzinfo=UTC), created_by=0,
    )


def test_surrogate_donor_dispatch_waits_on_doctor_1_only() -> None:
    events = [_sent("surrogate_verdict")]  # ф4 routes сурмама+донор to doctor 1
    d1 = compute_doctor_1st(events, now=_NOW)
    d2 = compute_doctor_2nd(events, now=_NOW)
    waiting = [s for s in (d1, d2) if s.awaiting_conclusion]
    assert len(waiting) == 1
    assert d1.awaiting_conclusion is True and d2.awaiting_conclusion is False
