"""display_age — DOB-derived age when a passport set date_of_birth, else the
stored anketa age (1c §4.7 / plan C9). Business day = Tashkent."""

from __future__ import annotations

from datetime import date, datetime

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.models.age import display_age
from libs.models.contact import Contact


def _contact(*, age: int | None = None, date_of_birth: date | None = None) -> Contact:
    ts = datetime(2026, 1, 1)
    return Contact(
        id=1, age=age, date_of_birth=date_of_birth, created_at=ts, updated_at=ts
    )


def test_dob_birthday_not_yet_passed() -> None:
    c = _contact(age=99, date_of_birth=date(2000, 7, 5))
    assert display_age(c, today=date(2026, 7, 4)) == 25


def test_dob_birthday_today() -> None:
    c = _contact(age=99, date_of_birth=date(2000, 7, 4))
    assert display_age(c, today=date(2026, 7, 4)) == 26


def test_dob_absent_falls_back_to_stored_age() -> None:
    assert display_age(_contact(age=30), today=date(2026, 7, 4)) == 30


def test_both_absent_returns_none() -> None:
    assert display_age(_contact(), today=date(2026, 7, 4)) is None


def test_default_today_uses_business_clock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # timezone.md: the default clock is business_today() — patch where used.
    import libs.models.age as age_mod

    monkeypatch.setattr(age_mod, "business_today", lambda: date(2026, 7, 4))
    c = _contact(date_of_birth=date(2000, 7, 5))
    assert display_age(c) == 25


# ---- properties (Post-work /test-quality) ----------------------------------


@given(
    dob=st.dates(min_value=date(1940, 1, 1), max_value=date(2026, 7, 4)),
    today=st.dates(min_value=date(2026, 7, 4), max_value=date(2080, 12, 31)),
)
@settings(max_examples=200, deadline=None)
def test_dob_age_is_full_years_elapsed(dob: date, today: date) -> None:
    age = display_age(_contact(age=99, date_of_birth=dob), today=today)
    assert age is not None
    year_diff = today.year - dob.year
    # Full years: year-diff when the birthday has passed, one less before it
    # (the exact-birthday boundary is pinned by the example tests above).
    before_birthday = (today.month, today.day) < (dob.month, dob.day)
    assert age == (year_diff - 1 if before_birthday else year_diff)
    assert age >= 0
