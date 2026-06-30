"""Tests for auto-criteria predicates (S17a).

Three boolean predicates drive the archive preconfirm 6-button grid coloring.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.handlers.archive.auto_criteria import (
    is_age_out_of_range,
    is_cesarean_too_many,
    is_no_children,
)


def _contact(
    *,
    age: int | None = 28,
    cesarean: int | None = 0,
    children: int | None = 1,
) -> Contact:
    return Contact.model_validate(
        {
            "id": 42,
            "name": "Test",
            "age": age,
            "cesarean_count": cesarean,
            "children_count": children,
            "created_at": datetime(2026, 1, 1),
            "updated_at": datetime(2026, 1, 1),
        }
    )


class TestIsAgeOutOfRange:
    def test_age_below_minimum(self) -> None:
        assert is_age_out_of_range(_contact(age=17)) is True

    def test_age_above_maximum(self) -> None:
        assert is_age_out_of_range(_contact(age=39)) is True

    def test_age_in_range(self) -> None:
        assert is_age_out_of_range(_contact(age=25)) is False

    def test_age_none(self) -> None:
        assert is_age_out_of_range(_contact(age=None)) is False

    def test_age_boundary_18(self) -> None:
        assert is_age_out_of_range(_contact(age=18)) is False

    def test_age_boundary_38(self) -> None:
        assert is_age_out_of_range(_contact(age=38)) is False

    @pytest.mark.parametrize(
        ("age", "expected"),
        [(17, True), (18, False), (19, False), (37, False), (38, False), (39, True)],
    )
    def test_boundaries(self, age: int, expected: bool) -> None:
        assert is_age_out_of_range(_contact(age=age)) is expected


class TestIsCesareanTooMany:
    def test_cesarean_ge_2(self) -> None:
        assert is_cesarean_too_many(_contact(cesarean=2)) is True

    def test_cesarean_3(self) -> None:
        assert is_cesarean_too_many(_contact(cesarean=3)) is True

    def test_cesarean_lt_2(self) -> None:
        assert is_cesarean_too_many(_contact(cesarean=1)) is False

    def test_cesarean_zero(self) -> None:
        assert is_cesarean_too_many(_contact(cesarean=0)) is False

    def test_cesarean_none(self) -> None:
        assert is_cesarean_too_many(_contact(cesarean=None)) is False


class TestIsNoChildren:
    def test_no_children(self) -> None:
        assert is_no_children(_contact(children=0)) is True

    def test_has_children(self) -> None:
        assert is_no_children(_contact(children=2)) is False

    def test_has_one_child(self) -> None:
        assert is_no_children(_contact(children=1)) is False

    def test_children_none(self) -> None:
        assert is_no_children(_contact(children=None)) is False
