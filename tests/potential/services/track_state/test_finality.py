"""compute_finality -- 3 finalization events end the pipeline."""

from datetime import datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, FinalStatus
from potential.services.track_state.finality import compute_finality


def _ev(
    et: EventType,
    ts: datetime,
    payload: dict[str, object] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=1,
        event_type=et,
        payload=payload or {},
        created_at=ts,
        created_by=None,
    )


def test_no_events_is_not_final() -> None:
    assert compute_finality([]) is None


def test_only_progressive_events_is_not_final() -> None:
    events = [_ev(EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1))]
    assert compute_finality(events) is None


@pytest.mark.parametrize(
    "event_type, expected_status",
    [
        (EventType.CONTACT_JOINED_PROGRAM, FinalStatus.JOINED),
        (EventType.CONTACT_ARCHIVED, FinalStatus.ARCHIVED),
        (EventType.CONTACT_RETURNED_TO_QUEUE, FinalStatus.RETURNED_TO_QUEUE),
    ],
)
def test_finalization_events_produce_correct_status(
    event_type: EventType,
    expected_status: FinalStatus,
) -> None:
    events = [
        _ev(EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1)),
        _ev(event_type, datetime(2026, 4, 20), payload={"reason": "x"}),
    ]
    final = compute_finality(events)
    assert final is not None
    assert final.status == expected_status
    assert final.at == datetime(2026, 4, 20).date()


def test_last_finalization_wins_if_two_present() -> None:
    events = [
        _ev(EventType.CONTACT_ARCHIVED, datetime(2026, 4, 10)),
        _ev(EventType.CONTACT_RETURNED_TO_QUEUE, datetime(2026, 4, 15)),
    ]
    final = compute_finality(events)
    assert final is not None
    # Reverse iteration picks the most recent (last) finalization event.
    assert final.status == FinalStatus.RETURNED_TO_QUEUE


def test_reason_extracted_when_present() -> None:
    events = [
        _ev(
            EventType.CONTACT_ARCHIVED,
            datetime(2026, 4, 10),
            payload={"short_ru": "не ответила", "short_uz": "javob bermadi"},
        ),
    ]
    final = compute_finality(events)
    assert final is not None
    # reason uses the ru variant as canonical (rendering picks by lang).
    assert final.reason == "не ответила"


def test_flown_finalizes_as_joined() -> None:
    ev = _ev(EventType.FLOWN, datetime(2026, 5, 20), payload={"date": "2026-05-20"})
    result = compute_finality([ev])
    assert result is not None
    assert result.status == FinalStatus.JOINED
    assert result.at == datetime(2026, 5, 20).date()


def test_not_flown_does_not_finalize() -> None:
    ev = _ev(
        EventType.NOT_FLOWN,
        datetime(2026, 5, 20),
        payload={
            "short_ru": "x",
            "short_uz": "x",
            "full_ru": "x",
            "full_uz": "x",
            "original_lang": "ru",
            "normalized_by_llm": True,
        },
    )
    result = compute_finality([ev])
    assert result is None


def test_dif_events_do_not_finalize() -> None:
    events = [
        _ev(
            EventType.DIF_RESCHEDULED,
            datetime(2026, 5, 1),
            payload={"new_date": "2026-05-15"},
        ),
        _ev(
            EventType.DIF_INJECTED,
            datetime(2026, 5, 15),
            payload={"date": "2026-05-15"},
        ),
        _ev(
            EventType.DIF_SKIPPED,
            datetime(2026, 5, 16),
            payload={
                "short_ru": "x",
                "short_uz": "x",
                "full_ru": "x",
                "full_uz": "x",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
        ),
    ]
    result = compute_finality(events)
    assert result is None


@given(st.lists(st.sampled_from(list(EventType)), max_size=30))
def test_finality_is_deterministic(event_types: list[EventType]) -> None:
    events = [
        _ev(et, datetime(2026, 4, 1 + i)) for i, et in enumerate(event_types[:28])
    ]
    a = compute_finality(events)
    b = compute_finality(events)
    assert a == b


@given(st.lists(st.sampled_from(list(EventType)), max_size=30))
def test_finality_idempotent_under_repeated_call(
    event_types: list[EventType],
) -> None:
    events = [
        _ev(et, datetime(2026, 4, 1 + i)) for i, et in enumerate(event_types[:28])
    ]
    first = compute_finality(events)
    second = compute_finality(events)
    assert first == second
    assert len(events) == len(event_types[:28])


@given(st.lists(st.sampled_from(list(EventType)), max_size=20))
def test_final_status_always_within_enum(
    event_types: list[EventType],
) -> None:
    events = [
        _ev(et, datetime(2026, 4, 1 + i)) for i, et in enumerate(event_types[:19])
    ]
    result = compute_finality(events)
    if result is not None:
        assert result.status in FinalStatus
