"""TrackStateKind must cover all states the render code needs to handle."""

from potential.models.enums import CardMode, FilterCategory, ReasonCode, TrackStateKind


def test_track_state_kind_has_all_s4_s6_members() -> None:
    """Phase S4: COKE_CLOSED removed.

    CLOSED_SUCCESS/NEGATIVE cover both finished and stopped.
    """
    expected = {
        "empty",
        "waiting_period",
        "coke_active",
        "analysis_active",
        "other_active",
        "closed_success",
        "closed_negative",
    }
    assert {k.value for k in TrackStateKind} == expected


def test_track_state_kind_no_coke_closed() -> None:
    """Phase S4: COKE_CLOSED removed."""
    assert "coke_closed" not in {k.value for k in TrackStateKind}


def test_reason_code_has_track_a_codes() -> None:
    """Phase S4: ReasonCode populated with the 4 track A codes."""
    assert {c.value for c in ReasonCode} == {
        "period_started",
        "coke_course_finished",
        "period_cancelled",
        "stopped_coke",
    }


def test_card_mode_has_all_five_modes() -> None:
    assert {m.value for m in CardMode} == {
        "normal",
        "other_active",
        "rejected",
        "in_program",
        "not_joined",
    }


def test_filter_category_has_ten_categories() -> None:
    assert len(FilterCategory) == 10
