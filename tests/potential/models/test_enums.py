"""TrackStateKind must cover all states the render code needs to handle."""

from potential.models.enums import (
    CardMode,
    EventType,
    FilterCategory,
    ReasonCode,
    TrackKind,
    TrackStateKind,
)


def test_track_state_kind_has_all_s4_s5_s6_members() -> None:
    """Phase S4: COKE_CLOSED removed. Phase S5: TREATMENT_ACTIVE added.
    Phase S15a: WAITING_DONOR_VERDICT added.

    CLOSED_SUCCESS/NEGATIVE cover both finished and stopped.
    """
    expected = {
        "empty",
        "waiting_period",
        "coke_active",
        "analysis_active",
        "treatment_active",
        "waiting_donor_verdict",
        "other_active",
        "closed_success",
        "closed_negative",
    }
    assert {k.value for k in TrackStateKind} == expected


def test_track_state_kind_no_coke_closed() -> None:
    """Phase S4: COKE_CLOSED removed."""
    assert "coke_closed" not in {k.value for k in TrackStateKind}


def test_treatment_active_kind_exists() -> None:
    """Phase S5: TREATMENT_ACTIVE added for Track B treatment lifecycle."""
    assert TrackStateKind.TREATMENT_ACTIVE.value == "treatment_active"


def test_reason_code_has_track_a_b_c_codes() -> None:
    """Phase S4: 4 Track A codes. Phase S5: 3 Track B. Phase S6: 2 Track C."""
    assert {c.value for c in ReasonCode} == {
        "period_started",
        "coke_course_finished",
        "period_cancelled",
        "stopped_coke",
        "no_show",
        "not_treated",
        "doctor_reject",
        "done",
        "other_cancelled",
    }


def test_done_reason_code_exists() -> None:
    """Phase S6: DONE for Track C completion."""
    assert ReasonCode.DONE.value == "done"


def test_other_cancelled_reason_code_exists() -> None:
    """Phase S6: OTHER_CANCELLED for Track C cancellation."""
    assert ReasonCode.OTHER_CANCELLED.value == "other_cancelled"


def test_no_show_reason_code_exists() -> None:
    """Phase S5: NO_SHOW for analyses cancellation."""
    assert ReasonCode.NO_SHOW.value == "no_show"


def test_not_treated_reason_code_exists() -> None:
    """Phase S5: NOT_TREATED for treatment cancellation."""
    assert ReasonCode.NOT_TREATED.value == "not_treated"


def test_doctor_reject_reason_code_exists() -> None:
    """Phase S5: DOCTOR_REJECT for doctor rejection verdict."""
    assert ReasonCode.DOCTOR_REJECT.value == "doctor_reject"


def test_card_mode_has_all_five_modes() -> None:
    assert {m.value for m in CardMode} == {
        "normal",
        "other_active",
        "rejected",
        "in_program",
        "not_joined",
    }


def test_track_d_event_types_exist() -> None:
    assert EventType.DIF_INJECTED.value == "dif_injected"
    assert EventType.DIF_SKIPPED.value == "dif_skipped"
    assert EventType.DIF_RESCHEDULED.value == "dif_rescheduled"
    assert EventType.FLOWN.value == "flown"
    assert EventType.NOT_FLOWN.value == "not_flown"
    assert EventType.FLIGHT_RESCHEDULED.value == "flight_rescheduled"


def test_track_kind_d_exists() -> None:
    assert TrackKind.D == "D"


def test_filter_category_has_five_s11_categories() -> None:
    """Phase S11: enum trimmed 10 → 5.

    Members: today_inbox / period / analyses / idle / finals.
    """
    assert {c.value for c in FilterCategory} == {
        "today_inbox",
        "period",
        "analyses",
        "idle",
        "finals",
    }
