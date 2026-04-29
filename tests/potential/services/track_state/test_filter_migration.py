"""Phase S11 — FilterCategory enum migration + defensive raw parser."""

from __future__ import annotations

import pytest
from structlog.testing import capture_logs

from potential.models.enums import FilterCategory
from potential.services.track_state.filter_migration import parse_filter_or_default


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("today_inbox", FilterCategory.TODAY_INBOX),
        ("period", FilterCategory.PERIOD),
        ("analyses", FilterCategory.ANALYSES),
        ("idle", FilterCategory.IDLE),
        ("finals", FilterCategory.FINALS),
        ("today", FilterCategory.TODAY_INBOX),
        ("overdue", FilterCategory.TODAY_INBOX),
        ("new", FilterCategory.TODAY_INBOX),
        ("waiting_period", FilterCategory.PERIOD),
        ("coke", FilterCategory.PERIOD),
        ("rejected", FilterCategory.FINALS),
        ("not_joined", FilterCategory.FINALS),
        ("other", None),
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
    matching = [e for e in cap_logs if e["event"] == "filter_legacy_value_normalised"]
    assert matching[0]["raw"] == "garbage_xxx"


def test_logs_info_on_legacy() -> None:
    with capture_logs() as cap_logs:
        parse_filter_or_default("overdue")
    events = [e["event"] for e in cap_logs]
    assert "filter_legacy_value_migrated" in events
