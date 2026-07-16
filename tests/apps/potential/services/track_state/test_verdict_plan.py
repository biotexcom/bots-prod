"""ф6 T1 — the verdict_plan fold: the ONE source for every plan hint.

Covers latest-wins per duty, started/done marks (🧪 via send_id → collected,
🤒 via the ACTION_SCHEDULED chain → close), superseded-id + malformed-mark
tolerance, both-doctor attribution, and the remaining() filter.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.verdict_plan import compute_verdict_plan


def _ev(eid: int, etype: str, payload: dict[str, Any]) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=EventType(etype),
        payload=payload,
        created_at=datetime(2026, 7, 15, tzinfo=UTC),
        created_by=None,
    )


def _step(order: int, step: str, *, closing: bool, text_ru: str = "") -> dict[str, Any]:
    return {
        "order": order,
        "step": step,
        "text_ru": text_ru or f"шаг {order}",
        "text_uz": "",
        "closing": closing,
    }


def test_latest_verdict_wins_per_duty() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False),
                     _step(2, "analyses", closing=True)]}),
        _ev(2, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "approved",
            "plan": [_step(1, "analyses", closing=False)]}),
    ]
    state = compute_verdict_plan(events)
    assert [s.order for s in state.steps] == [1]
    assert state.steps[0].doctor == "doctor_1st"
    assert state.steps[0].step == "analyses"


def test_sent_to_lab_stamp_starts_then_collected_finishes() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False),
                     _step(2, "analyses", closing=True)]}),
        _ev(2, "sent_to_lab", {"send_id": 7, "verdict_event_id": 1, "plan_step": 2,
            "appointment_date": "2026-07-18"}),
    ]
    state = compute_verdict_plan(events)
    assert state.steps[1].started and not state.steps[1].done
    assert [s.order for s in state.remaining()] == [1]
    done = compute_verdict_plan(
        [*events, _ev(3, "analyses_collected",
                      {"send_id": 7, "collected_on": "2026-07-20"})])
    assert done.steps[1].done
    # step 1 (treatment) is still unstarted → it remains; step 2 left the hint
    assert [s.order for s in done.remaining()] == [1]


def test_treatment_stamp_starts_then_chain_close_finishes() -> None:
    base = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False)]}),
        _ev(2, "action_scheduled", {"kind": "treatment", "end_date": "2026-08-01",
            "verdict_event_id": 1, "plan_step": 1}),
    ]
    started = compute_verdict_plan(base)
    assert started.steps[0].started and not started.steps[0].done

    extended = [*base, _ev(3, "action_extended",
                           {"previous_event_id": 2, "new_end_date": "2026-08-10"})]
    closed = compute_verdict_plan([
        *extended,
        _ev(4, "action_cancelled",
            {"previous_event_id": 3, "reason_code": "treatment_completed"}),
    ])
    assert closed.steps[0].done
    assert closed.remaining() == ()


def test_mark_citing_superseded_verdict_is_ignored() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "analyses", closing=True)]}),
        # a fresh verdict supersedes the whole plan
        _ev(2, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "approved",
            "plan": [_step(1, "analyses", closing=False)]}),
        # a mark citing the OLD (superseded) verdict id 1
        _ev(3, "sent_to_lab", {"send_id": 9, "verdict_event_id": 1, "plan_step": 1,
            "appointment_date": "2026-07-18"}),
    ]
    state = compute_verdict_plan(events)
    assert not state.steps[0].started


def test_legacy_events_produce_empty_state() -> None:
    events = [
        _ev(1, "analysis_result", {"verdict": "treatment_needed", "full_ru": "..."}),
        _ev(2, "action_scheduled",
            {"kind": "analysis", "appointment_date": "2026-07-18"}),
    ]
    assert compute_verdict_plan(events).steps == ()


def test_malformed_plan_step_mark_ignored() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "analyses", closing=True)]}),
        _ev(2, "sent_to_lab", {"send_id": 7, "verdict_event_id": 1, "plan_step": "x",
            "appointment_date": "2026-07-18"}),
    ]
    assert not compute_verdict_plan(events).steps[0].started


def test_both_doctors_attributed_and_remaining_filter() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False)]}),
        _ev(2, "doctor_verdict", {"duty": "donor_verdict", "kind": "cure_first",
            "plan": [_step(1, "analyses", closing=True)]}),
    ]
    state = compute_verdict_plan(events)
    doctors = {s.doctor for s in state.steps}
    assert doctors == {"doctor_1st", "doctor_2nd"}
    d1 = state.remaining(doctor="doctor_1st")
    assert len(d1) == 1 and d1[0].doctor == "doctor_1st"
    assert d1[0].step == "treatment"


def test_unknown_verdict_kind_produces_no_plan() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "banana",
            "plan": [_step(1, "analyses", closing=True)]}),
    ]
    assert compute_verdict_plan(events).steps == ()


def test_plan_step_carries_verdict_event_id() -> None:
    # f7 T14 bug #1: each step carries ITS OWN verdict's event id — the d2 step
    # must not inherit the global-max id (that was d1's launch bug).
    events = [
        _ev(3, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False)]}),
        _ev(7, "doctor_verdict", {"duty": "donor_verdict", "kind": "cure_first",
            "plan": [_step(1, "analyses", closing=True)]}),
    ]
    state = compute_verdict_plan(events)
    assert [s.verdict_event_id for s in state.steps] == [3, 7]


def test_both_doctors_remaining_property() -> None:
    # f7 T14 bundled refactor: True only when BOTH doctors still have steps.
    events = [
        _ev(3, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False)]}),
        _ev(7, "doctor_verdict", {"duty": "donor_verdict", "kind": "cure_first",
            "plan": [_step(1, "analyses", closing=True)]}),
    ]
    state = compute_verdict_plan(events)
    assert state.both_doctors_remaining is True
    one = compute_verdict_plan(events[:1])
    assert one.both_doctors_remaining is False
