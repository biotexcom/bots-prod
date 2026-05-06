"""Phase S15c1 — `compute_effective_program(contact, events)` per design §2.4.

Pure helper: collapses `contact.program_type` + the latest
`analysis_donor_result` event into the effective program string the header
renders. Donor rejection downgrades `'surrogate_donor'` → `'surrogate'`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from call_bot.models.contact import Contact
from call_bot.models.enums import ContactStatus
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType


def _contact(*, program_type: str | None) -> Contact:
    return Contact(
        id=1,
        status=ContactStatus.HOT,
        program_type=program_type,
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )


def _ev(
    eid: int,
    et: EventType,
    payload: dict[str, Any],
    when: datetime,
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": eid,
            "contact_id": 1,
            "event_type": et.value,
            "payload": payload,
            "created_at": when,
            "created_by": 8600100901,
        },
    )


def test_program_type_null_returns_none() -> None:
    assert compute_effective_program(_contact(program_type=None), []) is None


def test_surrogate_program_passthrough() -> None:
    assert (
        compute_effective_program(_contact(program_type="surrogate"), [])
        == "surrogate"
    )


def test_surrogate_donor_no_donor_event_stays_surrogate_donor() -> None:
    contact = _contact(program_type="surrogate_donor")
    assert compute_effective_program(contact, []) == "surrogate_donor"


def test_surrogate_donor_donor_ok_stays_surrogate_donor() -> None:
    contact = _contact(program_type="surrogate_donor")
    events = [
        _ev(
            5,
            EventType.ANALYSIS_DONOR_RESULT,
            {"verdict": "ok", "previous_event_id": 3},
            datetime(2026, 5, 22, tzinfo=UTC),
        ),
    ]
    assert compute_effective_program(contact, events) == "surrogate_donor"


def test_surrogate_donor_donor_rejected_downgrades_to_surrogate() -> None:
    contact = _contact(program_type="surrogate_donor")
    events = [
        _ev(
            5,
            EventType.ANALYSIS_DONOR_RESULT,
            {"verdict": "rejected", "previous_event_id": 3},
            datetime(2026, 5, 22, tzinfo=UTC),
        ),
    ]
    assert compute_effective_program(contact, events) == "surrogate"


def test_latest_donor_event_wins() -> None:
    contact = _contact(program_type="surrogate_donor")
    events = [
        _ev(
            5,
            EventType.ANALYSIS_DONOR_RESULT,
            {"verdict": "rejected"},
            datetime(2026, 5, 20, tzinfo=UTC),
        ),
        _ev(
            6,
            EventType.ANALYSIS_DONOR_RESULT,
            {"verdict": "ok"},
            datetime(2026, 5, 22, tzinfo=UTC),
        ),
    ]
    assert compute_effective_program(contact, events) == "surrogate_donor"


def test_non_donor_events_ignored() -> None:
    contact = _contact(program_type="surrogate_donor")
    events = [
        _ev(
            5,
            EventType.ANALYSIS_RESULT,
            {"verdict": "ok"},
            datetime(2026, 5, 15, tzinfo=UTC),
        ),
    ]
    assert compute_effective_program(contact, events) == "surrogate_donor"
