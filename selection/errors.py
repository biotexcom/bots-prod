"""Selection domain errors."""

from libs.errors import BaseAppError, InfraError


class SelectionError(BaseAppError):
    """Root for selection domain errors."""


class TopicCreationError(InfraError):
    """createForumTopic / editForumTopic call failed after retries (3x stamina)."""


class LLMApiError(InfraError):
    """Gemini API failed after retries — raised by LLMNormalizer (lands in S3)."""


class EventNotFoundError(SelectionError):
    """CandidateEvent not found by id — lookup during flow finalization (S4+)."""
