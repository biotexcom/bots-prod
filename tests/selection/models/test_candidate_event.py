"""Tests for CandidateEvent model."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from selection.models.candidate_event import CandidateEvent
from selection.models.enums import EventType


def test_frozen_instance_rejects_mutation() -> None:
    ev = CandidateEvent(
        id=1,
        contact_id=42,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_at=datetime.now(UTC),
        created_by=100,
    )
    with pytest.raises(ValidationError):
        ev.payload = {}  # type: ignore[misc]


def test_unknown_event_type_rejected() -> None:
    with pytest.raises(ValidationError):
        CandidateEvent(
            id=1,
            contact_id=1,
            event_type="bogus",  # type: ignore[arg-type]
            payload={},
            created_at=datetime.now(UTC),
            created_by=None,
        )


def test_payload_is_arbitrary_dict() -> None:
    ev = CandidateEvent(
        id=1,
        contact_id=42,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "coke", "expected_date": "2026-05-01", "nested": {"a": 1}},
        created_at=datetime.now(UTC),
        created_by=None,
    )
    assert ev.payload["nested"]["a"] == 1
