"""Tests for shared webhook utilities."""

from call_bot.api.routes.webhook_utils import parse_meta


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
