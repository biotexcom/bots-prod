"""S62: sub-filter button order — donor → doctor → treatment → analyses."""

from apps.potential.models.enums import FilterCategory, SubFilterKind
from apps.potential.services.track_state.filter_predicates import CATEGORY_SUBS


def test_track_b_sub_order_donor_before_doctor() -> None:
    subs = CATEGORY_SUBS[FilterCategory.TRACK_B]
    assert subs.index(SubFilterKind.DONOR) < subs.index(SubFilterKind.DOCTOR)


def test_track_b_sub_order_doctor_before_treatment() -> None:
    subs = CATEGORY_SUBS[FilterCategory.TRACK_B]
    assert subs.index(SubFilterKind.DOCTOR) < subs.index(SubFilterKind.TREATMENT)


def test_track_b_sub_order_treatment_before_analyses() -> None:
    subs = CATEGORY_SUBS[FilterCategory.TRACK_B]
    assert subs.index(SubFilterKind.TREATMENT) < subs.index(SubFilterKind.ANALYSES)


def test_track_a_coke_before_period() -> None:
    subs = CATEGORY_SUBS[FilterCategory.TRACK_A]
    assert subs.index(SubFilterKind.COKE) < subs.index(SubFilterKind.PERIOD)


def test_track_d_flight_before_dif() -> None:
    subs = CATEGORY_SUBS[FilterCategory.TRACK_D]
    assert subs.index(SubFilterKind.FLIGHT) < subs.index(SubFilterKind.DIF)
