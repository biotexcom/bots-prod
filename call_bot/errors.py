"""Exception hierarchy for call-bot project."""

from typing import Any

from libs.errors import BaseAppError, InfraError, UserError

# Backward-compat alias — existing code uses CallBotError as base
CallBotError = BaseAppError

# Re-export for existing imports
__all__ = [
    "AccessDeniedError",
    "BaseAppError",
    "BatchExhaustedError",
    "CallBotError",
    "ContactNotFoundError",
    "ImportValidationError",
    "InfraError",
    "NoEmailError",
    "PhoneValidationError",
    "SipNotFoundError",
    "SipNotReadyError",
    "UnitalkError",
    "UserError",
    "WrongPhoneError",
]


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
        super().__init__("Wrong phone format")


class NoEmailError(UserError):
    """Manager has no email — cannot sync to Sheets."""

    def __init__(self, *, manager_id: int) -> None:
        self.manager_id = manager_id
        super().__init__(f"Manager {manager_id} has no email")


class AccessDeniedError(CallBotError):
    """Trainee tried to access a contact not assigned to them."""

    def __init__(self, *, contact_id: int) -> None:
        super().__init__(f"Access denied to contact {contact_id}")
        self.contact_id = contact_id


class PhoneValidationError(CallBotError):
    """Phone validation failed in webapp form."""
