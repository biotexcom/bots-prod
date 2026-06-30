"""S26: new DONOR sub-filter + back-nav from sub-filter returns to filter overlay."""

from __future__ import annotations

from apps.potential.models.enums import FilterCategory, SubFilterKind
from apps.potential.services.track_state.filter_predicates import (
    CATEGORY_SUBS,
)


class TestDonorSubFilter:
    def test_donor_in_enum(self) -> None:
        assert hasattr(SubFilterKind, "DONOR")
        assert SubFilterKind.DONOR.value == "donor"

    def test_donor_in_category_subs_track_b(self) -> None:
        subs = CATEGORY_SUBS[FilterCategory.TRACK_B]
        assert SubFilterKind.DONOR in subs

    def test_track_b_has_four_subs(self) -> None:
        subs = CATEGORY_SUBS[FilterCategory.TRACK_B]
        assert len(subs) == 4
