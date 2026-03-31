"""Tests for CallPassportResult model."""

import pytest
from pydantic import ValidationError

from call_bot.models.ocr import CallPassportResult


class TestCallPassportResult:
    def test_full_name_all_parts(self) -> None:
        result = CallPassportResult(
            last_name="Ivanov",
            first_name="Ivan",
            middle_name="Ivanovich",
        )
        assert result.full_name() == "Ivanov Ivan Ivanovich"

    def test_full_name_no_middle(self) -> None:
        result = CallPassportResult(last_name="Karimov", first_name="Alisher")
        assert result.full_name() == "Karimov Alisher"

    def test_full_name_all_none(self) -> None:
        result = CallPassportResult()
        assert result.full_name() == ""

    def test_frozen(self) -> None:
        result = CallPassportResult(last_name="A", first_name="B")
        with pytest.raises(ValidationError):
            result.last_name = "X"  # type: ignore[misc]

    def test_error_field(self) -> None:
        result = CallPassportResult(error="фото размытое")
        assert result.error == "фото размытое"
        assert result.full_name() == ""

    def test_defaults_all_none(self) -> None:
        result = CallPassportResult()
        assert result.last_name is None
        assert result.first_name is None
        assert result.middle_name is None
        assert result.error is None

    def test_json_roundtrip(self) -> None:
        result = CallPassportResult(last_name="Ivanov", first_name="Ivan", error=None)
        json_str = result.model_dump_json()
        restored = CallPassportResult.model_validate_json(json_str)
        assert restored == result

    def test_json_schema_has_error_field(self) -> None:
        schema = CallPassportResult.model_json_schema()
        assert "error" in schema["properties"]
