from __future__ import annotations

from datetime import date
from typing import get_args

import pytest

from libs.common.report_window import (
    WINDOW_KINDS,
    WindowKind,
    report_window,
    validate_window,
)


def test_window_kinds_tuple_matches_literal() -> None:
    # Drift-lock: the runtime tuple must stay in sync with the WindowKind Literal.
    assert set(WINDOW_KINDS) == set(get_args(WindowKind.__value__))


def test_last_month_january_rolls_to_december(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "libs.common.timezone.business_today", lambda: date(2026, 1, 10)
    )
    assert report_window("last_month") == (date(2025, 12, 1), date(2025, 12, 31))


def test_last_month_march_handles_february(monkeypatch: pytest.MonkeyPatch) -> None:
    # Feb 2027 has 28 days (2027 is not a leap year).
    monkeypatch.setattr("libs.common.timezone.business_today", lambda: date(2027, 3, 5))
    assert report_window("last_month") == (date(2027, 2, 1), date(2027, 2, 28))


def test_last_month_march_leap_february(monkeypatch: pytest.MonkeyPatch) -> None:
    # Feb 2028 has 29 days (leap year).
    monkeypatch.setattr("libs.common.timezone.business_today", lambda: date(2028, 3, 5))
    assert report_window("last_month") == (date(2028, 2, 1), date(2028, 2, 29))


@pytest.fixture
def _today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "libs.common.timezone.business_today", lambda: date(2026, 6, 15)
    )


@pytest.mark.parametrize(
    "kind, start, end",
    [
        ("today", date(2026, 6, 15), date(2026, 6, 15)),
        ("yesterday", date(2026, 6, 14), date(2026, 6, 14)),
        ("last_7d", date(2026, 6, 9), date(2026, 6, 15)),
        ("last_14d", date(2026, 6, 2), date(2026, 6, 15)),
        ("this_month", date(2026, 6, 1), date(2026, 6, 15)),
        ("last_month", date(2026, 5, 1), date(2026, 5, 31)),
    ],
)
def test_report_window_tashkent(
    _today: None, kind: WindowKind, start: date, end: date
) -> None:
    assert report_window(kind) == (start, end)


def test_all_kinds_listed() -> None:
    assert set(WINDOW_KINDS) == {
        "today",
        "yesterday",
        "last_7d",
        "last_14d",
        "this_month",
        "last_month",
    }


def test_validate_window_rejects_reversed() -> None:
    with pytest.raises(ValueError, match=r"start.*end"):
        validate_window(date(2026, 6, 2), date(2026, 6, 1))


def test_validate_window_rejects_far_future(_today: None) -> None:
    with pytest.raises(ValueError, match="future"):
        validate_window(date(2027, 1, 1), date(2027, 2, 1))


def test_validate_window_accepts_normal(_today: None) -> None:
    validate_window(date(2026, 5, 1), date(2026, 5, 15))  # no raise


def test_validate_window_accepts_single_day(_today: None) -> None:
    # A one-day window (start == end, e.g. «за сегодня») must NOT be rejected;
    # guards the reversed-range check `>` from drifting to `>=`.
    validate_window(date(2026, 6, 10), date(2026, 6, 10))  # no raise


def test_validate_window_grace_allows_tomorrow_rejects_day_after(
    _today: None,
) -> None:
    # _FUTURE_GRACE_DAYS=1 (TZ slack): today+1 is allowed, today+2 is not.
    # Locks both the boundary `>` and the grace constant against mutation.
    validate_window(date(2026, 6, 16), date(2026, 6, 16))  # today+1 — no raise
    with pytest.raises(ValueError, match="future"):
        validate_window(date(2026, 6, 17), date(2026, 6, 17))  # today+2
