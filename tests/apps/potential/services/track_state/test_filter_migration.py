"""Phase S18b — FilterCategory enum migration + defensive raw parser."""

from __future__ import annotations

import pytest
from structlog.testing import capture_logs

from apps.potential.models.enums import FilterCategory
from apps.potential.services.track_state.filter_migration import parse_filter_or_default


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Current S18b values — passthrough
        ("new", FilterCategory.NEW),
        ("track_a", FilterCategory.TRACK_A),
        ("track_b", FilterCategory.TRACK_B),
        ("track_c", FilterCategory.TRACK_C),
        ("track_d", FilterCategory.TRACK_D),
        ("idle", FilterCategory.IDLE),
        # S11 legacy values — migrated
        ("today_inbox", None),
        ("period", FilterCategory.TRACK_A),
        ("analyses", FilterCategory.TRACK_B),
        ("finals", None),
        # Pre-S11 legacy values — migrated
        ("today", None),
        ("overdue", None),
        ("waiting_period", FilterCategory.TRACK_A),
        ("coke", FilterCategory.TRACK_A),
        ("other", FilterCategory.TRACK_C),
        ("rejected", None),
        ("not_joined", None),
        # Edge cases
        ("", None),
        (None, None),
        ("garbage_xxx", None),
    ],
)
def test_parse_filter_or_default(
    raw: str | None, expected: FilterCategory | None
) -> None:
    assert parse_filter_or_default(raw) == expected


def test_logs_warning_on_unknown() -> None:
    with capture_logs() as cap_logs:
        parse_filter_or_default("garbage_xxx")
    events = [e["event"] for e in cap_logs]
    assert "filter_legacy_value_normalised" in events


def test_logs_info_on_legacy_s11_value() -> None:
    with capture_logs() as cap_logs:
        parse_filter_or_default("period")
    events = [e["event"] for e in cap_logs]
    assert "filter_legacy_value_migrated" in events


def test_all_enum_values_are_current() -> None:
    """Every FilterCategory member round-trips through the parser."""
    for cat in FilterCategory:
        assert parse_filter_or_default(cat.value) == cat
