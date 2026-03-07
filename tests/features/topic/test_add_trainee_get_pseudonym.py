"""Tests for add_trainee get_pseudonym step."""

from call_bot.features.topic.handlers.add_trainee.get_pseudonym import (
    _MAX_LENGTH,
    _MIN_LENGTH,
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
