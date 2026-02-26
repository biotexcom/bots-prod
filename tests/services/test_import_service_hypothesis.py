"""Property-based tests for ImportService internals."""

from hypothesis import given, settings
from hypothesis import strategies as st

from call_bot.services.import_service import _normalize_phone, _sanitize


class TestNormalizePhoneProperties:
    @given(phone=st.from_regex(r"\+7\d{10}", fullmatch=True))
    def test_idempotent(self, phone: str) -> None:
        """Normalizing twice gives the same result."""
        once = _normalize_phone(phone)
        twice = _normalize_phone(once)
        assert once == twice

    @given(phone=st.from_regex(r"\+7\d{10}", fullmatch=True))
    def test_no_whitespace_in_result(self, phone: str) -> None:
        """Result never contains whitespace."""
        result = _normalize_phone(phone)
        assert result == result.strip()
        assert " " not in result
        assert "\t" not in result

    @given(
        phone=st.from_regex(r"\+7\d{10}", fullmatch=True),
        spaces=st.lists(
            st.sampled_from([" ", "\t", "\n"]),
            min_size=1,
            max_size=5,
        ),
    )
    def test_strips_any_whitespace(self, phone: str, spaces: list[str]) -> None:
        """Whitespace inserted anywhere is stripped."""
        # Insert spaces at random positions
        mangled = phone
        for i, s in enumerate(spaces):
            pos = (i * 3) % len(mangled) + 1
            mangled = mangled[:pos] + s + mangled[pos:]
        result = _normalize_phone(mangled)
        assert result == phone


class TestSanitizeProperties:
    @given(value=st.text(min_size=0, max_size=200))
    def test_no_formula_chars_at_start(self, value: str) -> None:
        """Result never starts with formula injection characters."""
        result = _sanitize(value)
        if result:
            assert result[0] not in "=+-@\t\r"

    @given(value=st.text(min_size=0, max_size=200))
    def test_idempotent(self, value: str) -> None:
        """Sanitizing twice gives the same result."""
        once = _sanitize(value)
        twice = _sanitize(once)
        assert once == twice

    @given(
        value=st.text(
            alphabet=st.characters(
                categories=["L", "N", "Zs"],
                exclude_characters="=+-@\t\r",
            ),
            min_size=1,
            max_size=50,
        ),
    )
    @settings(max_examples=50)
    def test_safe_strings_pass_through(self, value: str) -> None:
        """Strings without formula chars are preserved (after strip)."""
        result = _sanitize(value)
        assert result == value.strip()
