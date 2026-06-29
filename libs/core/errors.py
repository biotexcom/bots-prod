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


class ReportBuildError(InfraError):
    """Building a report file failed (DB read or workbook render). Generic across
    report tools (Потенциальные now, Обзвон in MCP2) so it lives in libs/ — the
    qa assistant surface catches it without importing a feature project. The
    consumer replies a bilingual fallback and `logger.exception`s so the error
    topic sees it (mirrors ArchiveWriteError's outer-boundary convention)."""


class ContactNotFoundError(BaseAppError):
    """Contact not found in database."""

    def __init__(self, *, contact_id: int) -> None:
        self.contact_id = contact_id
        super().__init__(f"Contact not found: {contact_id}")


class AccessDeniedError(BaseAppError):
    """Caller does not have permission to access the requested contact."""

    def __init__(self, *, contact_id: int) -> None:
        self.contact_id = contact_id
        super().__init__(f"Access denied to contact {contact_id}")
