"""S22a §7 + §10 — pin every multi-icon filter button label exactly.

Sort priority L→R: flight > DIF, treatment > doctor > analyses, coke > period.
"""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from apps.potential.models.enums import FilterCategory


@pytest.mark.parametrize(
    ("cat", "expected"),
    [
        (FilterCategory.NEW, "🆕"),
        (FilterCategory.TRACK_A, "💊🌙"),
        (FilterCategory.TRACK_B, "🤒🥼🧪"),
        (FilterCategory.TRACK_C, "🔖"),
        (FilterCategory.TRACK_D, "✈️💉"),
        (FilterCategory.IDLE, "💤"),
    ],
)
def test_icon_label_exact(cat: FilterCategory, expected: str) -> None:
    assert FilterMenuTemplates.icon_label(cat) == expected


def test_track_d_flight_before_dif() -> None:
    label = FilterMenuTemplates.icon_label(FilterCategory.TRACK_D)
    assert label.index("✈️") < label.index("💉")


def test_track_a_coke_before_period() -> None:
    label = FilterMenuTemplates.icon_label(FilterCategory.TRACK_A)
    assert label.index("💊") < label.index("🌙")


def test_track_b_treatment_first_doctor_second_analyses_third() -> None:
    label = FilterMenuTemplates.icon_label(FilterCategory.TRACK_B)
    pos_treatment = label.index("🤒")
    pos_doctor = label.index("🥼")
    pos_analyses = label.index("🧪")
    assert pos_treatment < pos_doctor < pos_analyses
