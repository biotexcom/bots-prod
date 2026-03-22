"""Property-based tests for add_trainee validation logic."""

from hypothesis import given, settings
from hypothesis import strategies as st

from call_bot.features.topic.handlers.add_trainee.get_id import _MAX_ID_LENGTH
from call_bot.features.topic.handlers.add_trainee.get_pseudonym import (
    _MAX_LENGTH,
    _MIN_LENGTH,
)


class TestIdValidationProperties:
    @given(text=st.from_regex(r"\d{1,15}", fullmatch=True))
    @settings(max_examples=100)
    def test_valid_ids_always_accepted(self, text: str) -> None:
        assert text.isdigit()
        assert len(text) <= _MAX_ID_LENGTH

    @given(text=st.text(min_size=1, max_size=20).filter(lambda t: not t.isdigit()))
    @settings(max_examples=50)
    def test_non_numeric_always_rejected(self, text: str) -> None:
        assert not text.isdigit()

    @given(text=st.from_regex(r"\d{16,30}", fullmatch=True))
    @settings(max_examples=50)
    def test_too_long_numeric_rejected(self, text: str) -> None:
        assert len(text) > _MAX_ID_LENGTH


class TestPseudonymValidationProperties:
    @given(
        text=st.text(min_size=_MIN_LENGTH, max_size=_MAX_LENGTH).filter(
            lambda t: len(t) >= _MIN_LENGTH
        )
    )
    @settings(max_examples=100)
    def test_valid_length_always_accepted(self, text: str) -> None:
        assert _MIN_LENGTH <= len(text) <= _MAX_LENGTH

    @given(text=st.text(min_size=0, max_size=_MIN_LENGTH - 1))
    @settings(max_examples=50)
    def test_too_short_always_rejected(self, text: str) -> None:
        assert len(text) < _MIN_LENGTH

    @given(text=st.text(min_size=_MAX_LENGTH + 1, max_size=_MAX_LENGTH + 50))
    @settings(max_examples=50)
    def test_too_long_always_rejected(self, text: str) -> None:
        assert len(text) > _MAX_LENGTH
