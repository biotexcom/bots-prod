"""fix-2 §4.6 — the conversation fold: per-performer rounds, one read watermark.

The design's own named failure is cross-performer read bleed (grill §5.1): a
global watermark would close the doctor thread when the manager read the lab.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.conversation_state import (
    ConversationPerformer,
    compute_conversation_state,
)

_NOW = datetime(2026, 7, 29, tzinfo=UTC)


def _ev(
    ev_id: int,
    event_type: EventType,
    payload: dict[str, Any],
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=101,
        event_type=event_type,
        payload=payload,
        created_at=_NOW,
        created_by=1,
    )


def _lab(ev_id: int, *, direction: str = "lab", **extra: Any) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.LAB_MESSAGE,
        {
            "direction": direction,
            "section": "analyses",
            "text_ru": f"lab {ev_id}",
            "sender_name": "Айнура",
            **extra,
        },
    )


def _doc(ev_id: int, *, direction: str = "doctor", **extra: Any) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.DOCTOR_MESSAGE,
        {
            "direction": direction,
            "section": "doctor",
            "text_ru": f"doc {ev_id}",
            "sender_name": "Наталья",
            **extra,
        },
    )


def _read(ev_id: int, performer: str, up_to: int) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.CONVERSATION_READ,
        {"performer": performer, "up_to_event_id": up_to},
    )


def test_a_lab_thread_folds_both_directions_in_id_order() -> None:
    state = compute_conversation_state([_lab(3), _lab(1, direction="manager"), _lab(2)])
    convo = state.for_performer(ConversationPerformer.LAB)
    assert [i.event_id for i in convo.items] == [1, 2, 3]
    assert [i.incoming for i in convo.items] == [False, True, True]


def test_a_manager_line_never_counts_as_unseen() -> None:
    state = compute_conversation_state([_lab(1, direction="manager"), _lab(2)])
    assert state.for_performer(ConversationPerformer.LAB).unseen_count == 1


def test_conversation_read_hides_everything_up_to_the_watermark() -> None:
    state = compute_conversation_state([_lab(1), _lab(2), _read(3, "lab", 2)])
    convo = state.for_performer(ConversationPerformer.LAB)
    assert convo.items == ()
    assert convo.unseen_count == 0


def test_the_next_message_starts_a_fresh_thread() -> None:
    """Owner: «если прочитано — начинается всё заново»."""
    state = compute_conversation_state([_lab(1), _lab(2), _read(3, "lab", 2), _lab(4)])
    convo = state.for_performer(ConversationPerformer.LAB)
    assert [i.event_id for i in convo.items] == [4]


def test_a_stale_lower_read_never_resurfaces_messages() -> None:
    """Post-work mutation probe: the HIGHEST watermark wins, not the latest.

    A stale double-press race can append a read with a LOWER `up_to_event_id`
    after a higher one; dropping the `max()` in `_read_watermarks` would
    resurface the already-read round and relight the badge."""
    events = [_lab(1), _lab(2), _read(3, "lab", 2), _read(4, "lab", 1)]
    convo = compute_conversation_state(events).for_performer(ConversationPerformer.LAB)
    assert convo.items == ()
    assert convo.unseen_count == 0


def test_a_lab_read_leaves_the_doctor_thread_untouched() -> None:
    """grill §5.1 — the design's own named failure."""
    state = compute_conversation_state([_lab(1), _doc(2), _read(3, "lab", 2)])
    assert state.for_performer(ConversationPerformer.LAB).items == ()
    assert state.for_performer(ConversationPerformer.DOCTOR_1ST).unseen_count == 1


def test_legacy_partner_messages_seen_still_hides_its_rows() -> None:
    """C13 — live girls carry the old event; without this every already-read
    message resurfaces as unread on ship day."""
    seen = _ev(
        2,
        EventType.PARTNER_MESSAGES_SEEN,
        {"section": "analyses", "up_to_event_id": 1},
    )
    state = compute_conversation_state([_lab(1), seen, _lab(3)])
    convo = state.for_performer(ConversationPerformer.LAB)
    assert [i.event_id for i in convo.items] == [3]


def test_the_performer_stamp_beats_the_inference() -> None:
    """C14 — legacy DOCTOR_MESSAGE payloads carry no attribution, so the fold
    infers; a stamped row must win over the inference."""
    state = compute_conversation_state([_doc(1, performer="doctor_2nd")])
    assert state.for_performer(ConversationPerformer.DOCTOR_2ND).unseen_count == 1
    assert state.for_performer(ConversationPerformer.DOCTOR_1ST).unseen_count == 0


def test_a_legacy_doctor_row_falls_back_to_the_first_doctor() -> None:
    state = compute_conversation_state([_doc(1)])
    assert state.for_performer(ConversationPerformer.DOCTOR_1ST).unseen_count == 1


def test_a_donor_question_infers_the_second_doctor() -> None:
    state = compute_conversation_state([_doc(1, question={"program": "donor"})])
    assert state.for_performer(ConversationPerformer.DOCTOR_2ND).unseen_count == 1


def test_file_kinds_pad_to_the_file_count() -> None:
    """C22 — kinds are additive, so a legacy row has none."""
    state = compute_conversation_state([_lab(1, file_ids=["a", "b"])])
    [item] = state.for_performer(ConversationPerformer.LAB).items
    assert item.file_kinds == ("document", "document")


def test_stamped_file_kinds_survive() -> None:
    state = compute_conversation_state(
        [_lab(1, file_ids=["a", "b"], file_kinds=["photo", "video"])]
    )
    [item] = state.for_performer(ConversationPerformer.LAB).items
    assert item.file_kinds == ("photo", "video")


def test_an_unknown_performer_in_a_read_hides_nothing() -> None:
    state = compute_conversation_state([_lab(1), _read(2, "astrologer", 99)])
    assert state.for_performer(ConversationPerformer.LAB).unseen_count == 1


# -- properties (test-quality: this is real fold logic) ----------------------

_PERFORMERS = ["lab", "doctor_1st", "doctor_2nd"]


@st.composite
def _messages(draw: st.DrawFn) -> list[CandidateEvent]:
    n = draw(st.integers(min_value=0, max_value=8))
    out: list[CandidateEvent] = []
    for i in range(1, n + 1):
        performer = draw(st.sampled_from(_PERFORMERS))
        direction = draw(st.sampled_from(["manager", "lab", "doctor"]))
        if performer == "lab":
            out.append(_lab(i, direction=direction, performer=performer))
        else:
            out.append(_doc(i, direction=direction, performer=performer))
    return out


@settings(max_examples=50, deadline=None)
@given(_messages(), st.sampled_from(_PERFORMERS), st.integers(0, 10))
def test_a_read_never_increases_any_unseen_count(
    events: list[CandidateEvent], performer: str, up_to: int
) -> None:
    before = compute_conversation_state(events)
    after = compute_conversation_state([*events, _read(999, performer, up_to)])
    for p in ConversationPerformer:
        assert (
            after.for_performer(p).unseen_count <= before.for_performer(p).unseen_count
        )


@settings(max_examples=50, deadline=None)
@given(_messages(), st.sampled_from(_PERFORMERS), st.integers(0, 10))
def test_a_read_only_touches_its_own_performer(
    events: list[CandidateEvent], performer: str, up_to: int
) -> None:
    before = compute_conversation_state(events)
    after = compute_conversation_state([*events, _read(999, performer, up_to)])
    for p in ConversationPerformer:
        if p.value == performer:
            continue
        assert after.for_performer(p) == before.for_performer(p)


@pytest.mark.parametrize("performer", list(ConversationPerformer))
def test_an_empty_fold_answers_every_performer(
    performer: ConversationPerformer,
) -> None:
    convo = compute_conversation_state([]).for_performer(performer)
    assert convo.items == () and convo.unseen_count == 0


def test_unseen_counts_come_from_the_conversation_fold() -> None:
    """C17: `FoldedStates.unseen_lab_msgs` / `unseen_doctor_msgs` keep their
    NAMES but change their SOURCE. RED against live code, whose
    `compute_unseen_*` ignores CONVERSATION_READ entirely."""
    from datetime import date

    from apps.potential.services.track_state.fold import fold_card_states

    events = [_lab(1), _lab(2), _read(3, "lab", 2), _doc(4), _doc(5)]
    folded = fold_card_states(events, now=date(2026, 7, 29))
    assert folded.unseen_lab_msgs == 0  # the read closed the lab round
    assert folded.unseen_doctor_msgs == 2


def test_doctor_unseen_sums_both_doctors() -> None:
    events = [_doc(1, performer="doctor_1st"), _doc(2, performer="doctor_2nd")]
    from datetime import date

    from apps.potential.services.track_state.fold import fold_card_states

    assert fold_card_states(events, now=date(2026, 7, 29)).unseen_doctor_msgs == 2


@pytest.mark.parametrize(
    "raw",
    ["abc", True, [1, 2], None, 3.5],
    ids=["string", "bool", "list", "missing", "float"],
)
def test_a_malformed_read_watermark_never_breaks_the_fold(raw: object) -> None:
    """`up_to_event_id` arrives from JSONB — a future writer's bad value or a
    manual DB fix must degrade to «no watermark», never crash the card render
    (post-work reviewer finding: these guards were untested)."""
    events = [_lab(1), _lab(2)]
    bad_read = _ev(
        3,
        EventType.CONVERSATION_READ,
        {"performer": "lab", "up_to_event_id": raw},
    )
    convo = compute_conversation_state([*events, bad_read]).for_performer(
        ConversationPerformer.LAB
    )
    # nothing hidden — a read that names no valid watermark hides nothing
    assert [i.event_id for i in convo.items] == [1, 2]
