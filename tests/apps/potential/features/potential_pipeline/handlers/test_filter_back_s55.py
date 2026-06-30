"""S55 bugfix 7 — filter Back button navigation levels."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.render.filter_view import (
    build_filter_keyboard,
)
from apps.potential.models.enums import FilterCategory, PotFilterAction, SubFilterKind


class TestFilterBackEnumExists:
    def test_back_from_sub_exists(self) -> None:
        assert PotFilterAction.BACK_FROM_SUB.value == "back_sub"

    def test_back_to_list_still_exists(self) -> None:
        assert PotFilterAction.BACK_TO_LIST.value == "back_to_list"


class TestFilterKeyboardBackAction:
    def test_level_1_uses_back_to_list(self) -> None:
        """Category picker (no subs) → Back sends BACK_TO_LIST."""
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts={FilterCategory.TRACK_A: 5},
        )
        back_row = kb.inline_keyboard[-1]
        back_btn = back_row[0]
        assert back_btn.callback_data is not None
        assert PotFilterAction.BACK_TO_LIST.value in back_btn.callback_data

    def test_level_2_uses_back_from_sub(self) -> None:
        """Sub-filter picker → Back sends BACK_FROM_SUB."""
        kb = build_filter_keyboard(
            active=FilterCategory.TRACK_A,
            counts={FilterCategory.TRACK_A: 5},
            sub_counts={SubFilterKind.COKE: 3, SubFilterKind.PERIOD: 2},
        )
        back_row = kb.inline_keyboard[-1]
        back_btn = back_row[0]
        assert back_btn.callback_data is not None
        assert PotFilterAction.BACK_FROM_SUB.value in back_btn.callback_data
