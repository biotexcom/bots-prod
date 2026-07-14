"""ф5 doctor-side vocabulary: chosen kinds, case-event members, reason codes,
and the potential `EventType` coercion that must land BEFORE any writer."""

from apps.doctor.models.enums import (
    VERDICT_REASON_CODES,
    ChosenKind,
    DoctorCaseEventType,
)
from apps.doctor.models.snapshot import CaseRound
from apps.potential.models.enums import EventType


def test_chosen_kind_has_the_4_topic_buttons() -> None:
    assert {k.value for k in ChosenKind} == {
        "approved",
        "approved_with_plan",
        "cure_first",
        "rejected",
    }


def test_case_event_type_gains_kind_chosen_and_verdict_committed() -> None:
    # `.value` — the string that lands in `doctor_case_events.event_type`; it is
    # the persisted contract, so it is what the drift-lock pins.
    assert DoctorCaseEventType.KIND_CHOSEN.value == "kind_chosen"
    assert DoctorCaseEventType.VERDICT_COMMITTED.value == "verdict_committed"


def test_reason_codes_are_the_25_harvest_themes_plus_other() -> None:
    assert len(VERDICT_REASON_CODES) == 26
    assert "other" in VERDICT_REASON_CODES
    assert "infection" in VERDICT_REASON_CODES


def test_event_type_coerces_doctor_verdict() -> None:
    assert EventType("doctor_verdict") is EventType.DOCTOR_VERDICT


def test_case_round_chosen_kind_round_trips_the_closed_type() -> None:
    rnd = CaseRound.model_validate(
        {"no": 1, "kind": "primary", "send_id": 5, "chosen_kind": "cure_first"}
    )
    assert rnd.chosen_kind is ChosenKind.CURE_FIRST
