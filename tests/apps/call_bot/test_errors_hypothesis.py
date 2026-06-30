"""Property-based tests for error hierarchy."""

from hypothesis import given, settings

from apps.call_bot.errors import (
    BatchExhaustedError,
    CallBotError,
    ContactNotFoundError,
)
from tests.strategies import contact_ids, error_messages


class TestCallBotErrorProperties:
    @given(message=error_messages)
    @settings(max_examples=50)
    def test_message_roundtrip(self, message: str) -> None:
        err = CallBotError(message=message)
        assert err.message == message
        assert str(err) == message

    @given(message=error_messages)
    @settings(max_examples=50)
    def test_catchable_as_exception(self, message: str) -> None:
        try:
            raise CallBotError(message=message)
        except Exception as e:
            assert isinstance(e, CallBotError)


class TestContactNotFoundErrorProperties:
    @given(contact_id=contact_ids)
    @settings(max_examples=50)
    def test_contact_id_preserved(self, contact_id: int) -> None:
        err = ContactNotFoundError(contact_id=contact_id)
        assert err.contact_id == contact_id

    @given(contact_id=contact_ids)
    @settings(max_examples=50)
    def test_contact_id_in_message(self, contact_id: int) -> None:
        err = ContactNotFoundError(contact_id=contact_id)
        assert str(contact_id) in str(err)


class TestBatchExhaustedProperties:
    def test_invariant_non_empty_message(self) -> None:
        err = BatchExhaustedError()
        assert len(str(err)) > 0
        assert err.message != ""
