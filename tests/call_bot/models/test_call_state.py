"""Tests for ContactState frozen dataclass."""

import pytest

from call_bot.errors import CallError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult


class TestContactStateDefaults:
    def test_all_defaults(self) -> None:
        state = ContactState()
        assert state.result is None
        assert state.seconds_talk == 0
        assert state.started_at is None
        assert state.phone is None
        assert state.before_call_error is None
        assert state.retry_count == 0
        assert state.lang == "ru"

    def test_with_result(self) -> None:
        state = ContactState(result=CallResult.ANSWER, seconds_talk=42)
        assert state.result is CallResult.ANSWER
        assert state.seconds_talk == 42

    def test_with_calling(self) -> None:
        state = ContactState(started_at=1234567890.5, phone="+79001234567")
        assert state.started_at == 1234567890.5
        assert state.phone == "+79001234567"

    def test_with_error(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_NOT_FOUND)
        assert state.before_call_error is CallError.SIP_NOT_FOUND

    def test_with_retry(self) -> None:
        state = ContactState(retry_count=1)
        assert state.retry_count == 1

    def test_with_lang(self) -> None:
        state = ContactState(lang="uz")
        assert state.lang == "uz"


class TestContactStateImmutability:
    def test_frozen(self) -> None:
        state = ContactState()
        with pytest.raises(AttributeError):
            state.result = CallResult.ANSWER  # type: ignore[misc]

    def test_slots(self) -> None:
        state = ContactState()
        assert not hasattr(state, "__dict__")

    def test_equality(self) -> None:
        a = ContactState(result=CallResult.BUSY, retry_count=1)
        b = ContactState(result=CallResult.BUSY, retry_count=1)
        assert a == b

    def test_inequality(self) -> None:
        a = ContactState(result=CallResult.BUSY)
        b = ContactState(result=CallResult.ANSWER)
        assert a != b
