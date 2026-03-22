"""Property-based tests for OCR models."""

from hypothesis import given, settings

from libs.ocr.models import PassportOcrResult
from tests.strategies import ocr_name_parts


class TestPassportOcrResultProperties:
    @given(last=ocr_name_parts, first=ocr_name_parts, middle=ocr_name_parts)
    @settings(max_examples=100)
    def test_full_name_never_crashes(
        self, last: str | None, first: str | None, middle: str | None
    ) -> None:
        result = PassportOcrResult(last, first, middle)
        name = result.full_name()
        assert isinstance(name, str)

    @given(last=ocr_name_parts, first=ocr_name_parts, middle=ocr_name_parts)
    @settings(max_examples=100)
    def test_full_name_no_leading_trailing_join_spaces(
        self, last: str | None, first: str | None, middle: str | None
    ) -> None:
        """Join never produces leading/trailing space from join separator."""
        result = PassportOcrResult(last, first, middle)
        name = result.full_name()
        # Parts may contain whitespace, but join separator " " shouldn't
        # produce leading/trailing spaces
        if name:
            assert not name.startswith(" ")
            assert not name.endswith(" ")

    @given(last=ocr_name_parts, first=ocr_name_parts, middle=ocr_name_parts)
    @settings(max_examples=100)
    def test_full_name_no_double_spaces(
        self, last: str | None, first: str | None, middle: str | None
    ) -> None:
        result = PassportOcrResult(last, first, middle)
        name = result.full_name()
        assert "  " not in name

    @given(last=ocr_name_parts, first=ocr_name_parts, middle=ocr_name_parts)
    @settings(max_examples=50)
    def test_full_name_contains_non_none_parts(
        self, last: str | None, first: str | None, middle: str | None
    ) -> None:
        result = PassportOcrResult(last, first, middle)
        name = result.full_name()
        for part in (last, first, middle):
            if part and part.strip():
                assert part.strip() in name

    @given(last=ocr_name_parts, first=ocr_name_parts, middle=ocr_name_parts)
    @settings(max_examples=50)
    def test_full_name_empty_iff_all_none_or_empty(
        self, last: str | None, first: str | None, middle: str | None
    ) -> None:
        result = PassportOcrResult(last, first, middle)
        name = result.full_name()
        has_any_value = any(p and p.strip() for p in (last, first, middle))
        if has_any_value:
            assert len(name) > 0
        else:
            assert name == ""
