"""Tests for service result dataclasses."""

import pytest

from call_bot.services.results import CallResult, ImportResult


class TestImportResult:
    def test_creation(self) -> None:
        result = ImportResult(total=50, imported=45, skipped=5)
        assert result.total == 50
        assert result.imported == 45
        assert result.skipped == 5

    def test_frozen(self) -> None:
        result = ImportResult(total=10, imported=10, skipped=0)
        with pytest.raises(AttributeError):
            result.total = 20  # type: ignore[misc]


class TestCallResult:
    def test_creation(self) -> None:
        result = CallResult(contact_id=42, status="called")
        assert result.contact_id == 42
        assert result.status == "called"

    def test_frozen(self) -> None:
        result = CallResult(contact_id=1, status="not_reached")
        with pytest.raises(AttributeError):
            result.status = "called"  # type: ignore[misc]
