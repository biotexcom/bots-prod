"""Potential domain errors."""

from libs.errors import BaseAppError, InfraError


class PotentialError(BaseAppError):
    """Root for potential domain errors."""


class TopicCreationError(InfraError):
    """createForumTopic / editForumTopic call failed after retries (3x stamina)."""


class LLMApiError(InfraError):
    """Gemini API failed after retries — raised by LLMNormalizer (lands in S3)."""


class EventNotFoundError(PotentialError):
    """CandidateEvent not found by id — lookup during flow finalization (S4+)."""
