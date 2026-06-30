"""Tests for ContactState frozen dataclass."""

import pytest

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallError, CallResult, Disposition


class TestContactStateDefaults:
    def test_all_defaults(self) -> None:
        state = ContactState()
        assert state.result is None
        assert state.seconds_talk == 0
        assert state.started_at is None
        assert state.phone is None
        assert state.before_call_error is None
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
        a = ContactState(result=CallResult.BUSY)
        b = ContactState(result=CallResult.BUSY)
        assert a == b

    def test_inequality(self) -> None:
        a = ContactState(result=CallResult.BUSY)
        b = ContactState(result=CallResult.ANSWER)
        assert a != b


class TestContactStateCause:
    def test_default_is_none(self) -> None:
        state = ContactState()
        assert state.cause is None

    def test_with_int_value(self) -> None:
        state = ContactState(cause=16)
        assert state.cause == 16

    def test_immutable(self) -> None:
        state = ContactState(cause=16)
        with pytest.raises(AttributeError):
            state.cause = 17  # type: ignore[misc]

    def test_equality_with_cause(self) -> None:
        a = ContactState(result=CallResult.NOANSWER, cause=16)
        b = ContactState(result=CallResult.NOANSWER, cause=16)
        assert a == b

    def test_inequality_different_cause(self) -> None:
        a = ContactState(result=CallResult.FAIL, cause=41)
        b = ContactState(result=CallResult.FAIL, cause=1)
        assert a != b


class TestContactStateAnswered:
    def test_default_false(self) -> None:
        state = ContactState()
        assert state.answered is False

    def test_explicit_true(self) -> None:
        state = ContactState(answered=True)
        assert state.answered is True

    def test_frozen(self) -> None:
        state = ContactState(answered=True)
        with pytest.raises(AttributeError):
            state.answered = False  # type: ignore[misc]


class TestContactStateDisposition:
    def test_default_is_none(self) -> None:
        assert ContactState().disposition is None

    def test_carries_disposition(self) -> None:
        state = ContactState(disposition=Disposition.WRONG_NUMBER.value)
        assert state.disposition == "wrong_number"

    def test_frozen(self) -> None:
        state = ContactState(disposition="no_answer")
        with pytest.raises(AttributeError):
            state.disposition = "busy"  # type: ignore[misc]
