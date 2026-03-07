import pytest

from call_bot.errors import (
    BatchExhaustedError,
    CallBotError,
    ContactNotFoundError,
    ImportValidationError,
    InfraError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    UserError,
    WrongPhoneError,
)
from libs.ocr.errors import OcrApiError, OcrExtractionError


class TestExceptionHierarchy:
    def test_call_bot_error_is_exception(self) -> None:
        assert issubclass(CallBotError, Exception)

    def test_contact_not_found_is_call_bot_error(self) -> None:
        assert issubclass(ContactNotFoundError, CallBotError)

    def test_batch_exhausted_is_call_bot_error(self) -> None:
        assert issubclass(BatchExhaustedError, CallBotError)

    def test_import_validation_is_call_bot_error(self) -> None:
        assert issubclass(ImportValidationError, CallBotError)


class TestUserErrorHierarchy:
    def test_user_error_is_call_bot_error(self) -> None:
        assert issubclass(UserError, CallBotError)

    def test_wrong_phone_is_user_error(self) -> None:
        assert issubclass(WrongPhoneError, UserError)

    def test_batch_exhausted_is_user_error(self) -> None:
        assert issubclass(BatchExhaustedError, UserError)

    def test_import_validation_is_user_error(self) -> None:
        assert issubclass(ImportValidationError, UserError)

    def test_ocr_extraction_is_user_error(self) -> None:
        assert issubclass(OcrExtractionError, UserError)


class TestInfraErrorHierarchy:
    def test_infra_error_is_call_bot_error(self) -> None:
        assert issubclass(InfraError, CallBotError)

    def test_unitalk_error_is_infra_error(self) -> None:
        assert issubclass(UnitalkError, InfraError)

    def test_sip_not_found_is_infra_error(self) -> None:
        assert issubclass(SipNotFoundError, InfraError)

    def test_sip_not_ready_is_infra_error(self) -> None:
        assert issubclass(SipNotReadyError, InfraError)

    def test_ocr_api_is_infra_error(self) -> None:
        assert issubclass(OcrApiError, InfraError)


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


class TestUnitalkErrorHierarchy:
    def test_unitalk_error_is_call_bot_error(self) -> None:
        err = UnitalkError("test")
        assert isinstance(err, CallBotError)

    def test_sip_not_found_error(self) -> None:
        err = SipNotFoundError(sip="10001")
        assert isinstance(err, UnitalkError)
        assert err.sip == "10001"
        assert "10001" in err.message

    def test_sip_not_ready_error(self) -> None:
        err = SipNotReadyError(sip="10001")
        assert isinstance(err, UnitalkError)
        assert err.sip == "10001"
        assert "10001" in err.message

    def test_wrong_phone_error(self) -> None:
        err = WrongPhoneError(phone="+998901234567")
        assert isinstance(err, UserError)
        assert err.phone == "+998901234567"
        assert "+998901234567" in err.message
