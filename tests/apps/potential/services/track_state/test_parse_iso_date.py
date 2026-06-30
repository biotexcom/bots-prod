"""Direct unit tests for parse_iso_date — the contract the Bug-4 guards rest on.

The list/counts resilience guards catch `(ValueError, KeyError)` per contact; the
`ValueError` arm depends on this helper raising on garbage, and the datetime-ISO
tolerance branch (`.split("T", 1)[0]`) is otherwise only exercised transitively.
"""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.services.track_state.analysis import parse_iso_date


def test_pure_date_iso() -> None:
    assert parse_iso_date("2026-04-02") == date(2026, 4, 2)


def test_full_datetime_iso_is_truncated_to_date() -> None:
    # The tolerance branch: a calendar `datetime.isoformat()` payload must fold
    # to its date, not raise.
    assert parse_iso_date("2026-04-02T00:00:00") == date(2026, 4, 2)
    assert parse_iso_date("2026-04-02T13:45:09.123456") == date(2026, 4, 2)


@pytest.mark.parametrize("raw", ["not-a-date", "", "2026-13-40", "02/04/2026"])
def test_non_iso_raises_valueerror(raw: str) -> None:
    # The Bug-4 guard's `except (ValueError, KeyError)` relies on this.
    with pytest.raises(ValueError):
        parse_iso_date(raw)
