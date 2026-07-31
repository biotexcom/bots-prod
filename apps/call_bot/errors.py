"""Exception hierarchy for call-bot project."""

from enum import StrEnum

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
    "ManualAddRefusalCode",
    "ManualAddRefused",
    "PhoneValidationError",
    "PipelineEntryWriteError",
    "SipNotFoundError",
    "SipNotReadyError",
    "UnitalkError",
    "UserError",
    "WrongPhoneError",
]


class ManualAddRefusalCode(StrEnum):
    """Why the save refused to adopt — one code, one bilingual webapp message."""

    TWO_CARDS = "two_cards"
    TAKEN = "taken"
    CALL_IN_PROGRESS = "call_in_progress"
    IN_PROGRAM = "in_program"


class ManualAddRefused(UserError):
    """The save re-evaluated the screen's branches and said no.

    Carries a CODE, never prose: the endpoint maps it 1:1 to a 409 detail and
    the webapp owns the wording. `contact_ids` is set for TWO_CARDS so the
    error topic shows the developer which two cards collided.
    """

    def __init__(
        self,
        code: ManualAddRefusalCode,
        *,
        manager_name: str | None = None,
        contact_ids: tuple[int, ...] = (),
    ) -> None:
        self.code = code
        self.manager_name = manager_name
        self.contact_ids = contact_ids
        # PII-free by contract (error-handling.md §6) — ids only, no phone.
        super().__init__(f"manual add refused: {code.value}")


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
