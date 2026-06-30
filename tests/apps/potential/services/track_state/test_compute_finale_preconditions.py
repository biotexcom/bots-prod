"""compute_finale_preconditions -- precondition check for the [Финал] button.

Covers the six rules from `docs/potential/final-flow.md` "Условие активности":
- both coke_course_finished + latest analysis_result(verdict=ok) -> met=True
- missing either component -> met=False
- superseded ok (later analysis_result with verdict != ok) -> met=False
- ANY finalization event in chain -> met=False, ids=None
- field order invariant (defends against accidental swap of the two id slots)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode
from apps.potential.models.finale import FinalePreconditions
from apps.potential.services.track_state.finale_preconditions import (
    compute_finale_preconditions,
)


def _ev(
    eid: int,
    et: EventType,
    ts: datetime,
    payload: dict[str, Any] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=et,
        payload=payload or {},
        created_at=ts,
        created_by=None,
    )


def _coke_finished(eid: int, ts: datetime) -> CandidateEvent:
    return _ev(
        eid,
        EventType.ACTION_COMPLETED,
        ts,
        payload={"reason_code": ReasonCode.COKE_COURSE_FINISHED.value},
    )


def _analysis_ok(eid: int, ts: datetime) -> CandidateEvent:
    return _ev(eid, EventType.ANALYSIS_RESULT, ts, payload={"verdict": "ok"})


def _analysis_treatment(eid: int, ts: datetime) -> CandidateEvent:
    return _ev(
        eid,
        EventType.ANALYSIS_RESULT,
        ts,
        payload={"verdict": "treatment_needed"},
    )


def _analysis_rejected(eid: int, ts: datetime) -> CandidateEvent:
    return _ev(
        eid,
        EventType.ANALYSIS_RESULT,
        ts,
        payload={"verdict": "rejected"},
    )


def test_empty_events_not_met() -> None:
    result = compute_finale_preconditions([])
    assert result == FinalePreconditions(
        met=False,
        previous_coke_event_id=None,
        previous_analysis_event_id=None,
    )


def test_only_coke_finished_not_met() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1)),
        _coke_finished(2, datetime(2026, 4, 10)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is False
    # Invariant: when met=False, both ids are None (no half-populated state).
    assert result.previous_coke_event_id is None
    assert result.previous_analysis_event_id is None


def test_only_analysis_ok_not_met() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1)),
        _analysis_ok(2, datetime(2026, 4, 10)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is False
    assert result.previous_coke_event_id is None
    assert result.previous_analysis_event_id is None


def test_both_present_met() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1)),
        _coke_finished(30, datetime(2026, 4, 10)),
        _analysis_ok(25, datetime(2026, 4, 15)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is True
    assert result.previous_coke_event_id == 30
    assert result.previous_analysis_event_id == 25


def test_both_present_returns_latest_event_ids() -> None:
    """Two coke_course_finished events -> picks the most recent one (event id 50)."""
    events = [
        _coke_finished(30, datetime(2026, 4, 10)),
        _analysis_ok(35, datetime(2026, 4, 15)),
        _coke_finished(50, datetime(2026, 4, 20)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is True
    assert result.previous_coke_event_id == 50
    assert result.previous_analysis_event_id == 35


def test_superseded_ok_verdict_not_met() -> None:
    """ok followed by treatment_needed -> met=False (later result supersedes)."""
    events = [
        _coke_finished(10, datetime(2026, 4, 10)),
        _analysis_ok(20, datetime(2026, 4, 15)),
        _analysis_treatment(30, datetime(2026, 4, 20)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is False
    assert result.previous_coke_event_id is None
    assert result.previous_analysis_event_id is None


def test_superseded_ok_by_rejected_not_met() -> None:
    """analysis_result(ok) followed by analysis_result(rejected) -> met=False."""
    events = [
        _coke_finished(10, datetime(2026, 4, 10)),
        _analysis_ok(20, datetime(2026, 4, 15)),
        _analysis_rejected(30, datetime(2026, 4, 20)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is False


@pytest.mark.parametrize(
    "final_event_type",
    [
        EventType.CONTACT_ARCHIVED,
        EventType.CONTACT_RETURNED_TO_QUEUE,
        EventType.CONTACT_JOINED_PROGRAM,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
        EventType.CONTACT_REJECTED,
        EventType.FLOWN,
    ],
)
def test_finalization_event_in_chain_blocks_preconditions(
    final_event_type: EventType,
) -> None:
    """Any finalization event in the chain -> met=False, ids=None.

    Even if both coke_course_finished + analysis_result(ok) are present
    earlier, a finalization event seals the contact's pipeline lifecycle.
    """
    events = [
        _coke_finished(10, datetime(2026, 4, 10)),
        _analysis_ok(20, datetime(2026, 4, 15)),
        _ev(30, final_event_type, datetime(2026, 4, 20), payload={"reason": "x"}),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is False
    assert result.previous_coke_event_id is None
    assert result.previous_analysis_event_id is None


def test_field_order_invariant() -> None:
    """Defends against accidental swap of the two id slots.

    The dataclass declares previous_coke_event_id BEFORE previous_analysis_event_id;
    `compute_finale_preconditions` must populate them in that exact order.
    """
    # Use deliberately distinct ids so a swap would be obvious.
    events = [
        _coke_finished(111, datetime(2026, 4, 10)),
        _analysis_ok(999, datetime(2026, 4, 15)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is True
    assert result.previous_coke_event_id == 111
    assert result.previous_analysis_event_id == 999
    # Direct attribute spelling -- positional unpacking would be a bug magnet.
    assert result.previous_coke_event_id != 999
    assert result.previous_analysis_event_id != 111


def test_iterable_input_consumed_correctly() -> None:
    """Generator input (single-pass Iterable) must produce same result as list."""

    def _gen() -> Any:
        yield _coke_finished(10, datetime(2026, 4, 10))
        yield _analysis_ok(20, datetime(2026, 4, 15))

    result = compute_finale_preconditions(_gen())
    assert result.met is True
    assert result.previous_coke_event_id == 10
    assert result.previous_analysis_event_id == 20


def test_unrelated_action_completed_ignored() -> None:
    """ACTION_COMPLETED with non-coke reason_code does NOT count toward coke."""
    events = [
        _ev(
            10,
            EventType.ACTION_COMPLETED,
            datetime(2026, 4, 10),
            payload={"reason_code": ReasonCode.PERIOD_STARTED.value},
        ),
        _analysis_ok(20, datetime(2026, 4, 15)),
    ]
    result = compute_finale_preconditions(events)
    assert result.met is False


# ---------------------------------------------------------------------------
# Property-based tests
# ---------------------------------------------------------------------------


_FINALIZATION_TYPES: frozenset[EventType] = frozenset(
    {
        EventType.CONTACT_ARCHIVED,
        EventType.CONTACT_RETURNED_TO_QUEUE,
        EventType.CONTACT_JOINED_PROGRAM,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
        EventType.CONTACT_REJECTED,
        EventType.FLOWN,
    },
)


@st.composite
def _arbitrary_event_chain(draw: Any) -> list[CandidateEvent]:
    n = draw(st.integers(min_value=0, max_value=20))
    out: list[CandidateEvent] = []
    for i in range(n):
        et = draw(st.sampled_from(list(EventType)))
        payload: dict[str, Any] = {}
        if et == EventType.ACTION_COMPLETED:
            payload["reason_code"] = draw(
                st.sampled_from(
                    [
                        ReasonCode.COKE_COURSE_FINISHED.value,
                        ReasonCode.PERIOD_STARTED.value,
                    ],
                ),
            )
        elif et == EventType.ANALYSIS_RESULT:
            payload["verdict"] = draw(
                st.sampled_from(["ok", "treatment_needed", "rejected"]),
            )
        out.append(
            _ev(
                eid=i + 1,
                et=et,
                ts=datetime(2026, 4, 1 + (i % 28)),
                payload=payload,
            ),
        )
    return out


@given(_arbitrary_event_chain())
def test_property_met_implies_both_ids_populated(
    events: list[CandidateEvent],
) -> None:
    """met=True ⟹ both event ids non-None."""
    result = compute_finale_preconditions(events)
    if result.met:
        assert result.previous_coke_event_id is not None
        assert result.previous_analysis_event_id is not None


@given(_arbitrary_event_chain())
def test_property_not_met_implies_missing_id_or_finalized(
    events: list[CandidateEvent],
) -> None:
    """met=False ⟹ either at least one id is None OR a finalization event exists."""
    result = compute_finale_preconditions(events)
    if not result.met:
        has_finalization = any(ev.event_type in _FINALIZATION_TYPES for ev in events)
        ids_incomplete = (
            result.previous_coke_event_id is None
            or result.previous_analysis_event_id is None
        )
        assert has_finalization or ids_incomplete


@given(_arbitrary_event_chain())
def test_property_finalization_forces_met_false(
    events: list[CandidateEvent],
) -> None:
    """Any finalization event in the chain ⟹ met=False AND both ids None."""
    if any(ev.event_type in _FINALIZATION_TYPES for ev in events):
        result = compute_finale_preconditions(events)
        assert result.met is False
        assert result.previous_coke_event_id is None
        assert result.previous_analysis_event_id is None


@given(_arbitrary_event_chain())
def test_property_deterministic(events: list[CandidateEvent]) -> None:
    """Same input -> same output (pure function)."""
    a = compute_finale_preconditions(events)
    b = compute_finale_preconditions(events)
    assert a == b
