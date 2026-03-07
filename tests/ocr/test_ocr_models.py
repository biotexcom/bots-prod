"""Tests for OCR models."""

import pytest

from libs.ocr.models import PassportOcrResult


class TestPassportOcrResult:
    def test_full_name_all_parts(self) -> None:
        result = PassportOcrResult("Ivanov", "Ivan", "Ivanovich")
        assert result.full_name() == "Ivanov Ivan Ivanovich"

    def test_full_name_no_middle(self) -> None:
        result = PassportOcrResult("Karimov", "Alisher", None)
        assert result.full_name() == "Karimov Alisher"

    def test_full_name_all_none(self) -> None:
        result = PassportOcrResult(None, None, None)
        assert result.full_name() == ""

    def test_frozen(self) -> None:
        result = PassportOcrResult("A", "B", "C")
        with pytest.raises(AttributeError):
            result.last_name = "X"  # type: ignore[misc]
