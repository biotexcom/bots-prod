"""Base error hierarchy for all bots in the monorepo."""


class BaseAppError(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str = "") -> None:
        self.message = message
        super().__init__(message)


class UserError(BaseAppError):
    """User mistake — handler should reply and return."""


class InfraError(BaseAppError):
    """External service failure — handler should reply, then raise or notify."""
