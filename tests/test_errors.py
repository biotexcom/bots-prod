import pytest

from call_bot.errors import (
    BatchExhaustedError,
    CallBotError,
    ContactNotFoundError,
    ImportValidationError,
)


class TestExceptionHierarchy:
    def test_call_bot_error_is_exception(self) -> None:
        assert issubclass(CallBotError, Exception)

    def test_contact_not_found_is_call_bot_error(self) -> None:
        assert issubclass(ContactNotFoundError, CallBotError)

    def test_batch_exhausted_is_call_bot_error(self) -> None:
        assert issubclass(BatchExhaustedError, CallBotError)

    def test_import_validation_is_call_bot_error(self) -> None:
        assert issubclass(ImportValidationError, CallBotError)


class TestCallBotError:
    def test_message(self) -> None:
        err = CallBotError(message="something broke")
        assert str(err) == "something broke"
        assert err.message == "something broke"

    def test_default_message(self) -> None:
        err = CallBotError()
        assert err.message == ""


class TestContactNotFoundError:
    def test_stores_contact_id(self) -> None:
        err = ContactNotFoundError(contact_id=42)
        assert err.contact_id == 42
        assert "42" in str(err)

    def test_is_catchable_as_call_bot_error(self) -> None:
        with pytest.raises(CallBotError):
            raise ContactNotFoundError(contact_id=1)


class TestBatchExhaustedError:
    def test_message(self) -> None:
        err = BatchExhaustedError()
        assert str(err) != ""

    def test_is_catchable_as_call_bot_error(self) -> None:
        with pytest.raises(CallBotError):
            raise BatchExhaustedError()


class TestImportValidationError:
    def test_stores_details(self) -> None:
        err = ImportValidationError(
            message="bad csv", row=5, details={"field": "phone"}
        )
        assert err.row == 5
        assert err.details == {"field": "phone"}
        assert "bad csv" in str(err)

    def test_defaults(self) -> None:
        err = ImportValidationError(message="fail")
        assert err.row is None
        assert err.details == {}
