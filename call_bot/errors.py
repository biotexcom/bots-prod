"""Exception hierarchy for call-bot project."""

from enum import StrEnum
from typing import Any


class CallError(StrEnum):
    """SIP call error types for card display."""

    SIP_NOT_FOUND = "sip_not_found"
    SIP_BUSY = "sip_busy"
    WRONG_PHONE = "wrong_phone"
    API_DOWN = "api_down"


class CallBotError(Exception):
    """Base exception for call-bot project."""

    def __init__(self, message: str = "") -> None:
        self.message = message
        super().__init__(message)


class UserError(CallBotError):
    """User mistake — handler should reply and return."""


class InfraError(CallBotError):
    """External service failure — handler should reply, then raise or notify."""


class ContactNotFoundError(CallBotError):
    """Contact not found in database."""

    def __init__(self, *, contact_id: int) -> None:
        self.contact_id = contact_id
        super().__init__(f"Contact not found: {contact_id}")


class BatchExhaustedError(UserError):
    """No more contacts available in the pool."""

    def __init__(self) -> None:
        super().__init__("No contacts available in the pool")


class ImportValidationError(UserError):
    """Error during CSV import validation."""

    def __init__(
        self,
        message: str,
        row: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.row = row
        self.details = details or {}
        super().__init__(message)


class UnitalkError(InfraError):
    """Base exception for Unitalk telephony errors."""


class SipNotFoundError(UnitalkError):
    """SIP line not found in Unitalk system."""

    def __init__(self, *, sip: str) -> None:
        self.sip = sip
        super().__init__(f"SIP not found: {sip}")


class SipNotReadyError(UnitalkError):
    """SIP line is offline or busy."""

    def __init__(self, *, sip: str) -> None:
        self.sip = sip
        super().__init__(f"SIP not ready: {sip}")


class WrongPhoneError(UserError):
    """Invalid phone number format."""

    def __init__(self, *, phone: str) -> None:
        self.phone = phone
        super().__init__(f"Wrong phone: {phone}")
