"""f9 post-work test-quality: property tests over the question fold.

`compute_question_state` promises to walk events "in event order" ITSELF
(docstrings of `_closure_flags` / the module) — the internal sort is the
guarantee, not the caller's `ORDER BY`. Mutation analysis showed every example
test feeds an already-ascending list, so dropping either `sorted(...)` survived;
this permutation property kills both mutants and pins the promise for any
future caller that folds an unordered event mix.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from hypothesis import given
from hypothesis import strategies as st

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.question_state import (
    compute_question_state,
)


def _ev(eid: int, etype: EventType, payload: dict[str, Any]) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 7, 19, 20, 0, tzinfo=UTC),
        created_by=None,
    )


def _question_ev(eid: int, program: str) -> CandidateEvent:
    return _ev(
        eid,
        EventType.DOCTOR_MESSAGE,
        {
            "direction": "manager",
            "text_ru": "можно ли её?",
            "text_uz": "uni mumkinmi?",
            "question": {"kind": "pre_entry", "program": program, "repeat": None},
        },
    )


def _pre_entry_ev(
    eid: int, question_event_id: int, program: str, answer: str
) -> CandidateEvent:
    return _ev(
        eid,
        EventType.PRE_ENTRY_DECISION,
        {
            "question_event_id": question_event_id,
            "program": program,
            "answer": answer,
            "full_ru": "",
            "full_uz": "",
            "clinician_kind": "doctor",
        },
    )


def _repeat_ev(eid: int, question_event_id: int, answer: str) -> CandidateEvent:
    return _ev(
        eid,
        EventType.REPEAT_ENTRY_DECISION,
        {
            "question_event_id": question_event_id,
            "answer": answer,
            "when_date": None,
            "clinician_kind": "nurse",
        },
    )


def _cancel_ev(eid: int, question_event_id: int) -> CandidateEvent:
    return _ev(
        eid,
        EventType.DOCTOR_QUESTION_CANCELLED,
        {"question_event_id": question_event_id, "full_ru": "передумали"},
    )


def _verdict_ev(eid: int, duty: str) -> CandidateEvent:
    return _ev(eid, EventType.DOCTOR_VERDICT, {"duty": duty, "kind": "approved"})


@st.composite
def _shuffled_scenarios(
    draw: st.DrawFn,
) -> tuple[list[CandidateEvent], list[CandidateEvent]]:
    """A chronological question/ruling/verdict mix + a permutation of it."""
    events: list[CandidateEvent] = []
    eid = 10
    for _ in range(draw(st.integers(min_value=0, max_value=4))):
        program = draw(st.sampled_from(["surrogate", "donor", "surrogate_donor"]))
        qid = eid
        events.append(_question_ev(qid, program))
        eid += 1
        closure = draw(st.sampled_from(["open", "pre", "repeat", "cancel"]))
        if closure == "pre":
            answer = draw(st.sampled_from(["yes", "no", "when"]))
            events.append(_pre_entry_ev(eid, qid, program, answer))
            eid += 1
        elif closure == "repeat":
            answer = draw(st.sampled_from(["yes", "no"]))
            events.append(_repeat_ev(eid, qid, answer))
            eid += 1
        elif closure == "cancel":
            events.append(_cancel_ev(eid, qid))
            eid += 1
        if draw(st.booleans()):
            duty = draw(st.sampled_from(["surrogate_verdict", "donor_verdict"]))
            events.append(_verdict_ev(eid, duty))
            eid += 1
    shuffled = draw(st.permutations(events))
    return events, list(shuffled)


@given(scenario=_shuffled_scenarios())
def test_fold_is_order_independent(
    scenario: tuple[list[CandidateEvent], list[CandidateEvent]],
) -> None:
    chronological, shuffled = scenario
    assert compute_question_state(shuffled) == compute_question_state(chronological)


@given(scenario=_shuffled_scenarios())
def test_per_performer_map_is_well_formed(
    scenario: tuple[list[CandidateEvent], list[CandidateEvent]],
) -> None:
    """fix-5 post-work: invariants of the by_performer map for ANY event mix.

    Each entry folds ITS key's question (a withdrawn one folds to the empty
    state, whose performer is None); entries never nest; and the top-level
    single-question view is always one of the entries (`compare=False` on
    by_performer makes direct equality compare the scalar fields)."""
    chronological, _ = scenario
    state = compute_question_state(chronological)
    for performer, sub in state.by_performer.items():
        assert sub.performer in (performer, None)
        assert not sub.by_performer
    if state.by_performer:
        assert any(state == sub for sub in state.by_performer.values())
