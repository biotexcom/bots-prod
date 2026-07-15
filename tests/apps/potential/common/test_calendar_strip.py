"""ф6 T13 — the CALENDAR strip composer + the weekday seatbelt check.

The strip hands the normalizer brain a two-week grid so a named weekday is a
lookup, never arithmetic; `weekday_mismatch` is the deterministic seatbelt that
refuses a confirm whose date disagrees with a weekday the manager named.
"""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.common.calendar_strip import calendar_strip, weekday_mismatch


def test_no_arg_strip_reads_the_frozen_business_clock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # testing.md #16: the no-arg default reads business_today() — freeze it.
    monkeypatch.setattr(
        "apps.potential.common.calendar_strip.business_today",
        lambda: date(2026, 7, 15),
    )
    assert calendar_strip().startswith("TODAY: 2026-07-15 (среда)\n")


def test_strip_exact_for_a_monday() -> None:
    assert calendar_strip(date(2026, 7, 13)) == (
        "TODAY: 2026-07-13 (понедельник)\n"
        "CALENDAR: эта неделя — пн 13 · вт 14 · ср 15 · чт 16 · пт 17 · сб 18 · вс 19\n"
        "          следующая — пн 20 · вт 21 · ср 22 · чт 23 · пт 24 · сб 25 · вс 26"
    )


def test_strip_starts_on_this_weeks_monday_for_a_midweek_today() -> None:
    # Wednesday 2026-07-15 → the strip still opens on Monday 2026-07-13.
    strip = calendar_strip(date(2026, 7, 15))
    assert strip.startswith("TODAY: 2026-07-15 (среда)\n")
    assert "эта неделя — пн 13 · вт 14 · ср 15" in strip
    assert "следующая — пн 20" in strip


def test_weekday_mismatch_names_the_clash() -> None:
    # «эту пятницу» but the picked date 2026-07-18 is a Saturday.
    directive = weekday_mismatch("отправь её в эту пятницу", "2026-07-18")
    assert directive is not None
    assert "2026-07-18" in directive
    assert "Saturday" in directive
    assert "Friday" in directive


def test_weekday_mismatch_none_when_weekday_matches() -> None:
    # 2026-07-17 IS a Friday.
    assert weekday_mismatch("отправь её в эту пятницу", "2026-07-17") is None


def test_weekday_mismatch_none_when_no_weekday_word() -> None:
    assert weekday_mismatch("отправь её на анализы завтра", "2026-07-18") is None


def test_weekday_mismatch_flags_accepted_false_positive() -> None:
    # «не в пятницу, а в субботу» against a Saturday date: the operative day
    # (суббота) matches, but the mentioned пятница clashes → a directive fires
    # anyway (the accepted G6 false positive — costs one extra confirm turn).
    directive = weekday_mismatch("не в пятницу, а в субботу", "2026-07-18")
    assert directive is not None


def test_weekday_mismatch_none_on_broken_iso() -> None:
    assert weekday_mismatch("в пятницу", "not-a-date") is None
