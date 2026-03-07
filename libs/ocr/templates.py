"""OCR templates — reusable across projects."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class OcrTemplates:
    """Bilingual OCR error messages."""

    @staticmethod
    def service_unavailable() -> str:
        return _t(
            ru="Сервис распознавания временно недоступен, попробуйте позже",
            uz="Tanib olish xizmati vaqtincha ishlamayapti, keyinroq urinib ko'ring",
        )

    @staticmethod
    def unreadable_photo() -> str:
        return _t(
            ru="Не удалось распознать данные, отправьте фото лучшего качества",
            uz="Ma'lumotlarni aniqlab bo'lmadi, sifatliroq surat yuboring",
        )
