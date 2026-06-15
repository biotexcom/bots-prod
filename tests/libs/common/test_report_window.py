from __future__ import annotations

from datetime import date

import pytest

from libs.common.report_window import (
    WINDOW_KINDS,
    WindowKind,
    report_window,
    validate_window,
)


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
