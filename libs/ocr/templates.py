"""OCR templates — Russian only (used in topic handlers by managers)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OcrTemplates:
    """OCR error messages for topic handlers."""

    @staticmethod
    def service_unavailable() -> str:
        return "❌ Сервис распознавания временно недоступен, попробуйте через 2 минуты"

    @staticmethod
    def unreadable_photo(reason: str) -> str:
        return f"⚠️ Не удалось распознать: {reason}"
