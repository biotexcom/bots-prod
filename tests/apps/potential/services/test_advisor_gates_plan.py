"""ф6 T6 — advisor STATE: gates line + numbered doctor plan (§4.10-a/b)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.call_bot.models.contact import Contact
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.services.advisor_context import (
    _render_current_state,
    _render_event,
)
from apps.potential.services.program_age_block import compute_program_age_block
from apps.potential.services.track_state.verdict_plan import PlanStep, VerdictPlanState

_NOW = datetime(2026, 7, 15, tzinfo=UTC)


def _contact(program_type: str) -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": None,
            "program_type": program_type,
            "created_at": _NOW,
            "updated_at": _NOW,
        }
    )


def _step(
    order: int, step: str, text_ru: str, *, started: bool = False, done: bool = False
) -> PlanStep:
    return PlanStep(
        order=order, step=step, text_ru=text_ru, text_uz="", closing=False,  # type: ignore[arg-type]
        doctor="doctor_1st", verdict_event_id=3, started=started, done=done,
    )


def _card(
    *,
    program_type: str = "surrogate",
    doctor_1st: Doctor1stState | None = None,
    verdict_plan: VerdictPlanState | None = None,
) -> PotentialCardData:
    block = compute_program_age_block(
        dob=None, anketa_age=30, effective_program=program_type,
        donor_rejected=False, today=date(2026, 7, 15),
    )
    return PotentialCardData(
        contact=_contact(program_type),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        verdict_plan=verdict_plan or VerdictPlanState(),
        age_block=block,
    )


def test_cure_first_state_has_gates_and_plan() -> None:
    plan = VerdictPlanState(steps=(_step(1, "treatment", "антибиотик"),))
    card = _card(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS, verdict="cure_first"
        ),
        verdict_plan=plan,
    )
    state = _render_current_state(card, None)
    assert "dif: blocked (cure_first)" in state
    assert "doctor plan: step 1 🤒 антибиотик" in state


def test_started_step_marked_done_omitted() -> None:
    plan = VerdictPlanState(
        steps=(
            _step(1, "treatment", "антибиотик", started=True),
            _step(2, "analyses", "мазок", done=True),
        )
    )
    card = _card(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS, verdict="cure_first"
        ),
        verdict_plan=plan,
    )
    state = _render_current_state(card, None)
    assert "step 1 🤒 антибиотик (started)" in state
    assert "мазок" not in state  # done step omitted


def test_no_history_state_has_no_gates_or_plan() -> None:
    state = _render_current_state(_card(), None)
    assert "dif: blocked" not in state
    assert "doctor plan:" not in state


def test_history_renders_program_switch_decided_by_doctor() -> None:
    ev = CandidateEvent(
        id=1, contact_id=1, event_type=EventType.PROGRAM_SWITCHED,
        payload={"prev_program": "surrogate", "program": "donor",
                 "decided_by": "doctor"},
        created_at=_NOW, created_by=None,
    )
    assert "(decided by doctor)" in _render_event(ev)


def test_plan_numbering_is_continuous_over_shown_steps() -> None:
    # f7 T14 bug #1: the advisor numbers the SHOWN (not-done) steps 1..n — the
    # same index _resolve_plan_stamp maps back, so the brain's number and the
    # stamp always agree even when an original order is done and omitted.
    plan = VerdictPlanState(
        steps=(
            _step(1, "treatment", "антибиотик", done=True),
            _step(2, "analyses", "мазок"),
        )
    )
    card = _card(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS, verdict="cure_first"
        ),
        verdict_plan=plan,
    )
    state = _render_current_state(card, None)
    assert "step 1 🧪 мазок" in state
    assert "step 2" not in state
