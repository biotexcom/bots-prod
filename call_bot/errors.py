"""Exception hierarchy for call-bot project."""

from libs.core.errors import (
    AccessDeniedError,
    BaseAppError,
    ContactNotFoundError,
    InfraError,
    UserError,
)

# Backward-compat alias — existing code uses CallBotError as base
CallBotError = BaseAppError

# Re-export for existing imports
__all__ = [
    "AccessDeniedError",
    "BaseAppError",
    "BatchExhaustedError",
    "CallBotError",
    "ContactNotFoundError",
    "InfraError",
    "PhoneValidationError",
    "PipelineEntryWriteError",
    "SipNotFoundError",
    "SipNotReadyError",
    "UnitalkError",
    "UserError",
    "WrongPhoneError",
]


class BatchExhaustedError(UserError):
    """No more contacts available in the pool."""

    def __init__(self) -> None:
        super().__init__("No contacts available in the pool")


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


class PhoneValidationError(CallBotError):
    """Phone validation failed in webapp form."""


class PipelineEntryWriteError(InfraError):
    """Pipeline-entry transaction failed (status/event/marker rolled back).

    Infra error: reply to the trainee + logger.exception so the topic gets it.
    """
