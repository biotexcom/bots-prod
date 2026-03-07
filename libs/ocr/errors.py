"""OCR error hierarchy."""

from call_bot.errors import CallBotError


class OcrError(CallBotError):
    """Base OCR error."""


class OcrApiError(OcrError):
    """Textract/Gemini API failure (network, auth, timeout)."""


class OcrExtractionError(OcrError):
    """Cannot extract name from OCR text (bad photo quality)."""
