"""Tests for error hierarchy — libs base + call_bot domain."""

import pytest

from apps.call_bot.errors import (
    BatchExhaustedError,
    CallBotError,
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from libs.core.errors import (
    AccessDeniedError,
    BaseAppError,
    InfraError,
    UserError,
)
from libs.core.errors import (
    ContactNotFoundError as LibsContactNotFoundError,
)


class TestBaseAppError:
    def test_is_exception(self) -> None:
        assert issubclass(BaseAppError, Exception)

    def test_message_attribute(self) -> None:
        err = BaseAppError("something broke")
        assert err.message == "something broke"
        assert str(err) == "something broke"

    def test_default_message_empty(self) -> None:
        err = BaseAppError()
        assert err.message == ""


class TestCallBotErrorAlias:
    def test_is_base_app_error(self) -> None:
        assert CallBotError is BaseAppError

    def test_domain_errors_catchable_as_call_bot_error(self) -> None:
        with pytest.raises(CallBotError):
            raise ContactNotFoundError(contact_id=1)


class TestUserErrorHierarchy:
    def test_user_error_is_base_app_error(self) -> None:
        assert issubclass(UserError, BaseAppError)

    def test_wrong_phone_is_user_error(self) -> None:
        assert issubclass(WrongPhoneError, UserError)

    def test_batch_exhausted_is_user_error(self) -> None:
        assert issubclass(BatchExhaustedError, UserError)


class TestInfraErrorHierarchy:
    def test_infra_error_is_base_app_error(self) -> None:
        assert issubclass(InfraError, BaseAppError)

    def test_unitalk_error_is_infra_error(self) -> None:
        assert issubclass(UnitalkError, InfraError)

    def test_sip_not_found_is_infra_error(self) -> None:
        assert issubclass(SipNotFoundError, InfraError)

    def test_sip_not_ready_is_infra_error(self) -> None:
        assert issubclass(SipNotReadyError, InfraError)


class TestContactNotFoundError:
    def test_stores_contact_id(self) -> None:
        err = ContactNotFoundError(contact_id=42)
        assert err.contact_id == 42
        assert "42" in str(err)

    def test_is_catchable_as_base(self) -> None:
        with pytest.raises(BaseAppError):
            raise ContactNotFoundError(contact_id=1)


class TestBatchExhaustedError:
    def test_message(self) -> None:
        err = BatchExhaustedError()
        assert str(err) != ""

    def test_is_catchable_as_base(self) -> None:
        with pytest.raises(BaseAppError):
            raise BatchExhaustedError()


class TestUnitalkErrorHierarchy:
    def test_unitalk_error_is_base_app_error(self) -> None:
        err = UnitalkError("test")
        assert isinstance(err, BaseAppError)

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
        assert "Wrong phone format" in err.message


class TestContactNotFoundErrorInLibs:
    def test_stores_contact_id(self) -> None:
        err = LibsContactNotFoundError(contact_id=42)
        assert err.contact_id == 42
        assert "42" in str(err)

    def test_is_base_app_error(self) -> None:
        assert issubclass(LibsContactNotFoundError, BaseAppError)

    def test_same_class_as_call_bot(self) -> None:
        assert LibsContactNotFoundError is ContactNotFoundError


class TestAccessDeniedErrorInLibs:
    def test_stores_contact_id(self) -> None:
        err = AccessDeniedError(contact_id=99)
        assert err.contact_id == 99

    def test_is_base_app_error(self) -> None:
        assert issubclass(AccessDeniedError, BaseAppError)

    def test_same_class_as_call_bot(self) -> None:
        from apps.call_bot.errors import AccessDeniedError as CbAccessDenied

        assert AccessDeniedError is CbAccessDenied
