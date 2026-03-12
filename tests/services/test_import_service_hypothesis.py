"""Property-based tests for import service pure functions."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from call_bot.errors import ImportValidationError
from call_bot.services.import_service import _decode, _sanitize, _validate_rows

# Strategies
_safe_text = st.text(
    alphabet=st.characters(
        categories=["L", "N", "Zs"],
        exclude_characters="=+-@\t\r",
    ),
    min_size=1,
    max_size=50,
)
# Known valid UZ mobile numbers (phonenumbers validates against metadata)
_valid_uz_phones = st.sampled_from(
    [
        "+998901234567",
        "+998911234567",
        "+998931234567",
        "+998941234567",
        "+998951234567",
        "+998971234567",
        "+998901111111",
        "+998902222222",
        "+998903333333",
        "+998904444444",
    ]
)
# ASCII text that round-trips cleanly through UTF-8
_ascii_text = st.text(
    alphabet=st.characters(
        categories=["L", "N", "P", "Zs"],
        min_codepoint=32,
        max_codepoint=126,
    ),
    min_size=1,
    max_size=200,
)


class TestSanitizeProperties:
    @given(value=st.text(min_size=0, max_size=200))
    @settings(max_examples=50)
    def test_no_formula_chars_at_start(self, value: str) -> None:
        """Result never starts with formula injection characters."""
        result = _sanitize(value)
        if result:
            assert result[0] not in "=+-@\t\r"

    @given(value=st.text(min_size=0, max_size=200))
    @settings(max_examples=50)
    def test_idempotent(self, value: str) -> None:
        """Sanitizing twice gives the same result."""
        once = _sanitize(value)
        twice = _sanitize(once)
        assert once == twice

    @given(value=_safe_text)
    @settings(max_examples=50)
    def test_safe_strings_pass_through(self, value: str) -> None:
        """Strings without formula chars are preserved (after strip)."""
        result = _sanitize(value)
        assert result == value.strip()


class TestDecodeProperties:
    @given(text=_ascii_text)
    @settings(max_examples=50)
    def test_utf8_roundtrip(self, text: str) -> None:
        """ASCII text decodes back to itself (stripped)."""
        encoded = text.encode("utf-8")
        if not encoded.strip():
            return  # whitespace-only is an error, skip
        result = _decode(encoded)
        assert result == text.strip()

    @given(text=_ascii_text)
    @settings(max_examples=50)
    def test_bom_stripped(self, text: str) -> None:
        """BOM is stripped from UTF-8-sig encoded text."""
        encoded = text.encode("utf-8-sig")
        if not encoded.strip():
            return
        result = _decode(encoded)
        assert not result.startswith("\ufeff")


class TestValidateRowsProperties:
    @given(phone=_valid_uz_phones)
    @settings(max_examples=50)
    def test_phone_always_e164(self, phone: str) -> None:
        """Valid UZ phone always produces E.164 format."""
        result = _validate_rows(["phone"], [[phone]])
        phone_val = result[0]["phone"]
        assert isinstance(phone_val, str)
        assert phone_val.startswith("+998")
        assert len(phone_val) == 13  # +998 + 9 digits

    @given(
        age=st.integers(min_value=0, max_value=100),
        phone=_valid_uz_phones,
    )
    @settings(max_examples=50)
    def test_int_field_preserved_in_range(self, age: int, phone: str) -> None:
        """In-range int values are stored as int."""
        result = _validate_rows(
            ["phone", "age"],
            [[phone, str(age)]],
        )
        assert result[0]["age"] == age

    @given(
        age=st.integers(min_value=101, max_value=10000),
        phone=_valid_uz_phones,
    )
    @settings(max_examples=50)
    def test_int_field_out_of_range_raises(self, age: int, phone: str) -> None:
        """Out-of-range int values raise ImportValidationError."""
        with pytest.raises(ImportValidationError):
            _validate_rows(["phone", "age"], [[phone, str(age)]])

    @given(
        blood_type=st.sampled_from(
            ["I+", "I-", "II+", "II-", "III+", "III-", "IV+", "IV-", "bilmayman"],
        ),
        phone=_valid_uz_phones,
    )
    @settings(max_examples=50)
    def test_valid_blood_type_accepted(
        self,
        blood_type: str,
        phone: str,
    ) -> None:
        """All valid blood types are accepted."""
        result = _validate_rows(
            ["phone", "blood_type"],
            [[phone, blood_type]],
        )
        assert result[0]["blood_type"] == blood_type
