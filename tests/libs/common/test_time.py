"""Tests for libs.common.time."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import MagicMock, patch

from libs.common.time import BUSINESS_TZ, business_today


def test_constant_is_tashkent() -> None:
    assert BUSINESS_TZ.key == "Asia/Tashkent"


def _patched_datetime(fake_utc: datetime) -> MagicMock:
    """Build a `datetime` mock whose `.now(tz)` returns the UTC moment converted into tz."""
    mock = MagicMock(wraps=datetime)
    mock.now.side_effect = lambda tz=None: (
        fake_utc.astimezone(tz) if tz else fake_utc.replace(tzinfo=None)
    )
    return mock


def test_business_today_before_utc_midnight_still_next_day_in_tashkent() -> None:
    # 2026-04-21 23:30 UTC → 2026-04-22 04:30 Tashkent (UTC+5)
    fake = datetime(2026, 4, 21, 23, 30, tzinfo=UTC)
    with patch("libs.common.time.datetime", _patched_datetime(fake)):
        assert business_today() == date(2026, 4, 22)


def test_business_today_after_tashkent_midnight_but_before_utc_midnight() -> None:
    # 2026-04-21 20:00 UTC → 2026-04-22 01:00 Tashkent
    fake = datetime(2026, 4, 21, 20, 0, tzinfo=UTC)
    with patch("libs.common.time.datetime", _patched_datetime(fake)):
        assert business_today() == date(2026, 4, 22)


def test_business_today_before_tashkent_midnight() -> None:
    # 2026-04-21 18:00 UTC → 2026-04-21 23:00 Tashkent
    fake = datetime(2026, 4, 21, 18, 0, tzinfo=UTC)
    with patch("libs.common.time.datetime", _patched_datetime(fake)):
        assert business_today() == date(2026, 4, 21)


def test_business_today_returns_real_date_without_patch() -> None:
    """Smoke: unpatched business_today produces a real date object."""
    result = business_today()
    assert isinstance(result, date)
