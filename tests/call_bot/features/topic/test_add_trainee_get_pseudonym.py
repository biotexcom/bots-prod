"""Tests for add_trainee get_pseudonym step."""

from call_bot.features.topic.handlers.add_trainee.get_pseudonym import (
    _MAX_LENGTH,
    _MIN_LENGTH,
    _PATTERN,
)


class TestPseudonymValidation:
    def test_valid_pseudonym(self) -> None:
        text = "TestName"
        assert _MIN_LENGTH <= len(text) <= _MAX_LENGTH

    def test_too_short(self) -> None:
        text = "AB"
        assert len(text) < _MIN_LENGTH

    def test_too_long(self) -> None:
        text = "A" * 51
        assert len(text) > _MAX_LENGTH

    def test_min_length_valid(self) -> None:
        text = "ABC"
        assert len(text) >= _MIN_LENGTH

    def test_max_length_valid(self) -> None:
        text = "A" * 50
        assert len(text) <= _MAX_LENGTH


class TestPseudonymRegex:
    def test_accepts_latin(self) -> None:
        assert _PATTERN.fullmatch("John Doe")

    def test_accepts_cyrillic(self) -> None:
        assert _PATTERN.fullmatch("Иван Иванов")

    def test_accepts_digits(self) -> None:
        assert _PATTERN.fullmatch("User123")

    def test_accepts_hyphen(self) -> None:
        assert _PATTERN.fullmatch("Anna-Maria")

    def test_rejects_emoji(self) -> None:
        assert not _PATTERN.fullmatch("Hello 😀")

    def test_rejects_special_chars(self) -> None:
        assert not _PATTERN.fullmatch("user@name")

    def test_rejects_too_short(self) -> None:
        assert not _PATTERN.fullmatch("AB")

    def test_rejects_too_long(self) -> None:
        assert not _PATTERN.fullmatch("A" * 51)

    def test_accepts_exactly_3_chars(self) -> None:
        assert _PATTERN.fullmatch("Abc")

    def test_accepts_exactly_50_chars(self) -> None:
        assert _PATTERN.fullmatch("A" * 50)

    def test_rejects_rtl_override(self) -> None:
        assert not _PATTERN.fullmatch("test\u202eevil")
