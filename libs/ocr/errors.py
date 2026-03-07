"""OCR error hierarchy."""

from call_bot.errors import InfraError, UserError


class OcrApiError(InfraError):
    """Textract/Gemini API failure (network, auth, timeout)."""


class OcrExtractionError(UserError):
    """Cannot extract name from OCR text (bad photo quality)."""
