"""💬 unseen-counter read-model (1d §D-4.8) — a pure fold over
candidate_events; restart-proof by construction (no Redis).

The pending-identity half this file was named after is RETIRED (queue №2): its
fold, its model and its card banner were deleted, and the open-question reminder
now lives in the producer dialog. The file keeps its name until T45 renames it
together with the `lab-receive.md` row that cites it."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.list_page import ContactRow
from apps.potential.services.track_state.fold import (
    build_candidate_row,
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


def test_candidate_row_carries_unseen() -> None:
    contact = ContactRow(
        id=100,
        name="Анна",
        pipeline_added_at=datetime(2026, 7, 1, tzinfo=UTC),
    )
    row = build_candidate_row(contact, [_lab_msg(1)], now=_NOW)
    # T42: the lab lane counts ZERO — the manager reads that conversation in
    # her Russian room as it happens, and a badge for messages he has already
    # seen elsewhere only teaches him to ignore badges. The DOCTOR lane below
    # is untouched, which is what makes this an unwiring and not a removal.
    assert row.unseen_lab_msgs == 0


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
