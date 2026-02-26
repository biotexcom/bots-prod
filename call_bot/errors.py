"""Exception hierarchy for call-bot project."""

from typing import Any


class CallBotError(Exception):
    """Base exception for call-bot project."""

    def __init__(self, message: str = "") -> None:
        self.message = message
        super().__init__(message)


class ContactNotFoundError(CallBotError):
    """Contact not found in database."""

    def __init__(self, *, contact_id: int) -> None:
        self.contact_id = contact_id
        super().__init__(f"Contact not found: {contact_id}")


class BatchExhaustedError(CallBotError):
    """No more contacts available in the pool."""

    def __init__(self) -> None:
        super().__init__("No contacts available in the pool")


class ImportValidationError(CallBotError):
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
