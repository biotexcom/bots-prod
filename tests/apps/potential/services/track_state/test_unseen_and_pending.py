"""💬 unseen counter + pending-identity read-models (1d §D-4.8/§D-4.3) —
pure folds over candidate_events; restart-proof by construction (no Redis)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.list_page import ContactRow
from apps.potential.models.pending_identity import PendingIdentity
from apps.potential.services.track_state.fold import (
    build_candidate_row,
    compute_pending_identity,
    compute_unseen_lab_msgs,
)

_NOW = date(2026, 7, 6)


def _ev(
    event_type: EventType,
    payload: dict[str, object],
    *,
    ev_id: int,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 7, 5, tzinfo=UTC),
        created_by=1,
    )


def _lab_msg(ev_id: int, direction: str = "lab") -> CandidateEvent:
    return _ev(
        EventType.LAB_MESSAGE,
        {"direction": direction, "section": "analyses", "text_uz": "x"},
        ev_id=ev_id,
    )


def test_unseen_counts_only_lab_direction() -> None:
    evs = [
        _lab_msg(1, direction="manager"),
        _lab_msg(2, direction="lab"),
        _lab_msg(3, direction="lab"),
    ]
    assert compute_unseen_lab_msgs(evs) == 2


def test_seen_marker_clears_up_to_id() -> None:
    evs = [
        _lab_msg(1),
        _lab_msg(2),
        _ev(
            EventType.PARTNER_MESSAGES_SEEN,
            {"section": "analyses", "up_to_event_id": 2},
            ev_id=3,
        ),
        _lab_msg(4),
    ]
    assert compute_unseen_lab_msgs(evs) == 1  # only the post-marker message


def test_unseen_zero_when_no_messages() -> None:
    assert compute_unseen_lab_msgs([]) == 0


def test_pending_identity_set_and_cleared_by_refuted_pair() -> None:
    pending = _ev(
        EventType.IDENTITY_CHECK_PENDING,
        {"other_contact_id": 7, "matched_on": ["phone"]},
        ev_id=1,
    )
    assert compute_pending_identity([pending]) == PendingIdentity(
        other_contact_id=7, matched_on=("phone",)
    )
    refuted = _ev(
        EventType.CONTACT_LINK_SUSPECTED,
        {"other_contact_id": 7, "confirmed": False},
        ev_id=2,
    )
    assert compute_pending_identity([pending, refuted]) is None


def test_pending_identity_cleared_by_confirmed_pair() -> None:
    evs = [
        _ev(
            EventType.IDENTITY_CHECK_PENDING,
            {"other_contact_id": 7, "matched_on": ["passport_no"]},
            ev_id=1,
        ),
        _ev(
            EventType.CONTACT_LINK_SUSPECTED,
            {"other_contact_id": 7, "confirmed": True},
            ev_id=2,
        ),
    ]
    assert compute_pending_identity(evs) is None


def test_pending_identity_other_pair_does_not_clear() -> None:
    evs = [
        _ev(
            EventType.IDENTITY_CHECK_PENDING,
            {"other_contact_id": 7, "matched_on": ["dob"]},
            ev_id=1,
        ),
        _ev(
            EventType.CONTACT_LINK_SUSPECTED,
            {"other_contact_id": 8, "confirmed": True},  # a DIFFERENT pair
            ev_id=2,
        ),
    ]
    assert compute_pending_identity(evs) == PendingIdentity(
        other_contact_id=7, matched_on=("dob",)
    )


def test_pending_identity_earlier_link_does_not_clear() -> None:
    # Only a link AFTER the pending event answers it.
    evs = [
        _ev(
            EventType.CONTACT_LINK_SUSPECTED,
            {"other_contact_id": 7, "confirmed": False},
            ev_id=1,
        ),
        _ev(
            EventType.IDENTITY_CHECK_PENDING,
            {"other_contact_id": 7, "matched_on": ["phone"]},
            ev_id=2,
        ),
    ]
    assert compute_pending_identity(evs) is not None


def test_candidate_row_carries_unseen() -> None:
    contact = ContactRow(
        id=100,
        name="Анна",
        pipeline_added_at=datetime(2026, 7, 1, tzinfo=UTC),
    )
    row = build_candidate_row(contact, [_lab_msg(1)], now=_NOW)
    assert row.unseen_lab_msgs == 1
