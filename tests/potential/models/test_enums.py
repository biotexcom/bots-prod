"""TrackStateKind must cover all states the render code needs to handle."""

from potential.models.enums import CardMode, FilterCategory, TrackStateKind


def test_track_state_kind_has_all_s2_s6_members() -> None:
    expected = {
        "empty",
        "waiting_period",
        "coke_active",
        "coke_closed",
        "analysis_active",
        "other_active",
        "closed_success",
        "closed_negative",
    }
    assert {k.value for k in TrackStateKind} == expected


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
