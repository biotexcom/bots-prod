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
    unread_partner_message_events,
)

_NOW = date(2026, 7, 6)


# Post-work: the `compute_unseen_*` wrappers died with T10 (the badge counts
# come from the conversation fold now); these helpers keep the LEGACY reader's
# semantics pinned — `conversation_state`'s hidden-rows pass still relies on
# them (C13).
def _unseen_lab(evs: list[CandidateEvent], *, section: str = "analyses") -> int:
    return len(
        unread_partner_message_events(
            evs, event_type=EventType.LAB_MESSAGE, direction="lab", section=section
        )
    )


def _unseen_doctor(evs: list[CandidateEvent]) -> int:
    return len(
        unread_partner_message_events(
            evs,
            event_type=EventType.DOCTOR_MESSAGE,
            direction="doctor",
            section="doctor",
        )
    )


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
    assert _unseen_lab(evs) == 2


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
    assert _unseen_lab(evs) == 1  # only the post-marker message


def test_unseen_zero_when_no_messages() -> None:
    assert _unseen_lab([]) == 0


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


# -- f7: the doctor section + per-item seen (Clarify 1) ----------------------


def _doctor_msg(ev_id: int, group_key: int | None = None) -> CandidateEvent:
    return _ev(
        EventType.DOCTOR_MESSAGE,
        {
            "direction": "doctor",
            "section": "doctor",
            "text_ru": "x",
            "group_key": group_key if group_key is not None else ev_id,
        },
        ev_id=ev_id,
    )


def test_unseen_subtracts_per_item_seen_ids() -> None:
    events = [
        _doctor_msg(10),
        _doctor_msg(11),
        _ev(
            EventType.PARTNER_MESSAGES_SEEN,
            {"section": "doctor", "seen_event_ids": [11]},
            ev_id=12,
        ),
    ]
    assert _unseen_doctor(events) == 1  # 10 unread, 11 item-seen


def test_watermark_still_honored_with_items() -> None:
    events = [
        _doctor_msg(10),
        _doctor_msg(11),
        _doctor_msg(13),
        _ev(
            EventType.PARTNER_MESSAGES_SEEN,
            {"section": "doctor", "up_to_event_id": 10},
            ev_id=12,
        ),
        _ev(
            EventType.PARTNER_MESSAGES_SEEN,
            {"section": "doctor", "seen_event_ids": [13]},
            ev_id=14,
        ),
    ]
    assert _unseen_doctor(events) == 1  # only 11 remains unread


def test_lab_section_gains_item_seen() -> None:
    events = [
        _lab_msg(20),
        _lab_msg(21),
        _ev(
            EventType.PARTNER_MESSAGES_SEEN,
            {"section": "analyses", "seen_event_ids": [20]},
            ev_id=22,
        ),
    ]
    assert _unseen_lab(events) == 1


def test_candidate_row_carries_unseen_doctor() -> None:
    contact = ContactRow(
        id=100,
        name="Girl",
        pipeline_added_at=datetime(2026, 7, 5, tzinfo=UTC),
        program_type=None,
    )
    row = build_candidate_row(contact, [_doctor_msg(10)], now=_NOW)
    assert row.unseen_doctor_msgs == 1
