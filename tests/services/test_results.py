"""Tests for service result dataclasses."""

import pytest

from call_bot.models.import_result import ImportResult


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
