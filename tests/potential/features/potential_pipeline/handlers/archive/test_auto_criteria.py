"""Tests for `build_archive_suggestions` (Phase S6 Phase 8).

Pure function over `Contact` + `CardMode` + optional doctor-reject reason
pair. Verifies the boundary matrix (age 17/18/19/37/38/39, cesarean 0..3,
children 0/1/2), the doctor-reject reuse path (only fires when
card_mode == REJECTED, copies reason_ru / reason_uz INDEPENDENTLY), and
property invariants (length 0..4, codes from the closed _AUTO_CRITERIA_CODES
frozenset).
"""

from __future__ import annotations

from datetime import datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from call_bot.models.contact import Contact
from potential.features.potential_pipeline.handlers.archive.auto_criteria import (
    _AUTO_CRITERIA_CODES,
    build_archive_suggestions,
)
from potential.models.enums import CardMode


def _contact(
    *,
    age: int | None = 28,
    cesarean: int | None = 0,
    children: int | None = 1,
) -> Contact:
    """Build a frozen Contact with the bits relevant to auto-criteria.

    All other Contact fields default to a benign value; the auto-criteria
    builder ignores them.
    """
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


# ---- age boundaries ----------------------------------------------------


@pytest.mark.parametrize(
    ("age", "expect_match"),
    [
        (17, True),
        (18, False),
        (19, False),
        (37, False),
        (38, False),
        (39, True),
    ],
)
def test_age_boundary_matches(age: int, expect_match: bool) -> None:
    contact = _contact(age=age, cesarean=0, children=1)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    codes = {s.code for s in suggestions}
    if expect_match:
        assert "age_out_of_range" in codes
    else:
        assert "age_out_of_range" not in codes


def test_age_none_skips_age_rule() -> None:
    contact = _contact(age=None)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    codes = {s.code for s in suggestions}
    assert "age_out_of_range" not in codes


# ---- cesarean boundaries ----------------------------------------------


@pytest.mark.parametrize(
    ("count", "expect_match"),
    [
        (0, False),
        (1, False),
        (2, True),
        (3, True),
    ],
)
def test_cesarean_boundary_matches(count: int, expect_match: bool) -> None:
    contact = _contact(age=28, cesarean=count, children=1)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    codes = {s.code for s in suggestions}
    if expect_match:
        assert "cesarean_too_many" in codes
    else:
        assert "cesarean_too_many" not in codes


def test_cesarean_none_skips_cesarean_rule() -> None:
    contact = _contact(cesarean=None)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    codes = {s.code for s in suggestions}
    assert "cesarean_too_many" not in codes


# ---- children boundary -------------------------------------------------


@pytest.mark.parametrize(
    ("count", "expect_match"),
    [
        (0, True),
        (1, False),
        (2, False),
    ],
)
def test_no_children_match(count: int, expect_match: bool) -> None:
    contact = _contact(age=28, cesarean=0, children=count)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    codes = {s.code for s in suggestions}
    if expect_match:
        assert "no_children" in codes
    else:
        assert "no_children" not in codes


def test_children_none_skips_no_children_rule() -> None:
    """A None `children_count` means "unknown" -- DO NOT auto-suggest."""
    contact = _contact(children=None)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    codes = {s.code for s in suggestions}
    assert "no_children" not in codes


# ---- combined matches --------------------------------------------------


def test_three_criteria_match_at_once() -> None:
    """Worst case: age 17 + cesarean 2 + no children -> 3 suggestions."""
    contact = _contact(age=17, cesarean=2, children=0)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    codes = [s.code for s in suggestions]
    assert codes == ["age_out_of_range", "cesarean_too_many", "no_children"]


# ---- doctor-reject reuse ----------------------------------------------


def test_doctor_reject_reused_only_when_card_mode_is_rejected() -> None:
    contact = _contact(age=28, cesarean=0, children=1)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.REJECTED,
        final_reason_ru="бесплодие 2 степени",
        final_reason_uz="bepushtlik 2 darajasi",
    )
    codes = [s.code for s in suggestions]
    assert codes == ["doctor_reject_reused"]


def test_doctor_reject_reused_skipped_in_normal_mode_even_with_pair() -> None:
    contact = _contact(age=28, cesarean=0, children=1)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.NORMAL,
        final_reason_ru="бесплодие 2 степени",
        final_reason_uz="bepushtlik 2 darajasi",
    )
    assert all(s.code != "doctor_reject_reused" for s in suggestions)


def test_doctor_reject_reused_skipped_when_pair_missing() -> None:
    contact = _contact(age=28, cesarean=0, children=1)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.REJECTED,
        final_reason_ru=None,
        final_reason_uz=None,
    )
    assert suggestions == []


def test_doctor_reject_reused_preserves_bilingual_pair_independently() -> None:
    """reason_ru + reason_uz are COPIED separately, NOT duplicated.

    Pre-mortem HIGH#1: the source event carries a real bilingual pair from
    `analysis_result(verdict=rejected)`; we must surface BOTH halves on the
    suggestion so trainees in either language see the actual doctor text.
    """
    contact = _contact(age=28, cesarean=0, children=1)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.REJECTED,
        final_reason_ru="бесплодие 2 степени",
        final_reason_uz="bepushtlik 2 darajasi",
    )
    assert len(suggestions) == 1
    s = suggestions[0]
    assert s.reason_ru == "бесплодие 2 степени"
    assert s.reason_uz == "bepushtlik 2 darajasi"
    # Independence check: ru !== uz (they were not duplicated).
    assert s.reason_ru != s.reason_uz


def test_doctor_reject_reused_with_auto_criteria() -> None:
    """REJECTED + age out of range -> both auto + doctor reuse suggestions."""
    contact = _contact(age=17, cesarean=0, children=1)
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=CardMode.REJECTED,
        final_reason_ru="x",
        final_reason_uz="y",
    )
    codes = [s.code for s in suggestions]
    assert codes == ["age_out_of_range", "doctor_reject_reused"]


# ---- property invariants ----------------------------------------------


@given(
    age=st.one_of(st.none(), st.integers(min_value=10, max_value=60)),
    cesarean=st.one_of(st.none(), st.integers(min_value=0, max_value=5)),
    children=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
    rejected=st.booleans(),
)
def test_suggestions_invariants(
    age: int | None,
    cesarean: int | None,
    children: int | None,
    rejected: bool,
) -> None:
    contact = _contact(age=age, cesarean=cesarean, children=children)
    final_ru = "ru reason" if rejected else None
    final_uz = "uz reason" if rejected else None
    mode = CardMode.REJECTED if rejected else CardMode.NORMAL
    suggestions = build_archive_suggestions(
        contact,
        "ru",
        card_mode=mode,
        final_reason_ru=final_ru,
        final_reason_uz=final_uz,
    )
    # Length 0..4 (3 auto + optional doctor reuse).
    assert 0 <= len(suggestions) <= 4
    # All codes from the closed enumeration.
    assert all(s.code in _AUTO_CRITERIA_CODES for s in suggestions)
    # No duplicate codes.
    codes = [s.code for s in suggestions]
    assert len(codes) == len(set(codes))
    # Doctor reuse only when REJECTED + pair given.
    if rejected and final_ru is not None and final_uz is not None:
        # May or may not appear depending on auto matches, but if it does
        # appear it must be LAST (appended after the auto-criteria loop).
        if "doctor_reject_reused" in codes:
            assert codes[-1] == "doctor_reject_reused"
    else:
        assert "doctor_reject_reused" not in codes
