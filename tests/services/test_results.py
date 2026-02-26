"""Tests for service result dataclasses."""

import pytest

from call_bot.services.results import CallResult, ImportResult


class TestImportResult:
    def test_creation(self) -> None:
        result = ImportResult(total=50, imported=45, skipped=5, errors=[])
        assert result.total == 50
        assert result.imported == 45
        assert result.skipped == 5
        assert result.errors == []

    def test_frozen(self) -> None:
        result = ImportResult(total=10, imported=10, skipped=0, errors=[])
        with pytest.raises(AttributeError):
            result.total = 20  # type: ignore[misc]

    def test_with_errors(self) -> None:
        errors = ["Row 2: invalid phone", "Row 5: duplicate"]
        result = ImportResult(total=10, imported=8, skipped=0, errors=errors)
        assert len(result.errors) == 2


class TestCallResult:
    def test_creation(self) -> None:
        result = CallResult(contact_id=42, status="called")
        assert result.contact_id == 42
        assert result.status == "called"

    def test_frozen(self) -> None:
        result = CallResult(contact_id=1, status="not_reached")
        with pytest.raises(AttributeError):
            result.status = "called"  # type: ignore[misc]
