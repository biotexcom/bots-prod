"""Tests for shared webhook utilities."""

from hypothesis import given, settings
from hypothesis import strategies as st

from apps.call_bot.api.routes.webhook_utils import parse_meta


class TestParseMetaProperty:
    @given(
        contact_id=st.integers(min_value=0, max_value=10**15),
        telegram_id=st.integers(min_value=0, max_value=10**15),
    )
    @settings(max_examples=100)
    def test_roundtrip(self, contact_id: int, telegram_id: int) -> None:
        """parse_meta(f"{cid}:{tid}") == (cid, tid) for all valid ints."""
        meta = f"{contact_id}:{telegram_id}"
        result = parse_meta(meta)
        assert result == (contact_id, telegram_id)

    @given(text=st.text(min_size=0, max_size=50))
    @settings(max_examples=100)
    def test_never_crashes(self, text: str) -> None:
        """parse_meta never raises — returns tuple or None."""
        result = parse_meta(text)
        assert result is None or (
            isinstance(result, tuple)
            and len(result) == 2
            and isinstance(result[0], int)
            and isinstance(result[1], int)
        )


class TestParseMeta:
    def test_valid_meta(self) -> None:
        assert parse_meta("42:111222") == (42, 111222)

    def test_invalid_no_colon(self) -> None:
        assert parse_meta("no-colon") is None

    def test_invalid_non_numeric(self) -> None:
        assert parse_meta("abc:def") is None

    def test_empty_string(self) -> None:
        assert parse_meta("") is None

    def test_extra_colons(self) -> None:
        """Only first colon is the split point."""
        result = parse_meta("42:111:222")
        assert result is None  # "111:222" is not a valid int
