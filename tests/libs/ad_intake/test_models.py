"""IntakeKind + value-object smoke (frozen, slots)."""

from __future__ import annotations

import pytest

from libs.ad_intake import AdDedupMatch, IntakeOutcome, ManagerSeat


def test_intake_outcome_supports_skipped() -> None:
    out = IntakeOutcome(kind="skipped", contact_id=7, manager_pseudonym=None)
    assert out.kind == "skipped"


def test_skipped_outcome_rejects_manager_pseudonym() -> None:
    # A skip never assigns, so naming a manager is an illegal state — fail fast.
    with pytest.raises(ValueError, match="skipped"):
        IntakeOutcome(kind="skipped", contact_id=7, manager_pseudonym="Petrov")


def test_value_objects_are_frozen() -> None:
    seat = ManagerSeat(
        telegram_id=1, pseudonym="P", last_assigned_at=None, assigned_count=0
    )
    with pytest.raises(AttributeError):
        seat.telegram_id = 2  # type: ignore[misc]
    match = AdDedupMatch(contact_id=1, status="new", assigned_pseudonym=None)
    with pytest.raises(AttributeError):
        match.status = "x"  # type: ignore[misc]
