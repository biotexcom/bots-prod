"""Tests for CandidateEvent model."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType


def test_frozen_instance_rejects_mutation() -> None:
    ev = CandidateEvent(
        id=1,
        contact_id=42,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_at=datetime.now(UTC),
        created_by=100,
    )
    with pytest.raises(FrozenInstanceError):
        ev.payload = {}  # type: ignore[misc]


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
