"""Get passport templates — step 2 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetPassportTemplates:
    """Passport photo messages."""

    @staticmethod
    def ask_passport_photo() -> str:
        return _t(
            ru="📷 Отправьте фото паспорта",
            uz="📷 Pasport suratini yuboring",
        )

    @staticmethod
    def processing_photo() -> str:
        return _t(ru="⏳ Обрабатываю...", uz="⏳ Qayta ishlanmoqda...")

    @staticmethod
    def passport_result(*, name: str) -> str:
        return _t(
            ru=f"✅ Распознано: {name}",
            uz=f"✅ Aniqlandi: {name}",
        )

    @staticmethod
    def invalid_document_type() -> str:
        return _t(
            ru="⚠️ Отправьте изображение, а не документ другого типа",
            uz="⚠️ Boshqa turdagi hujjat emas, rasm yuboring",
        )

    @staticmethod
    def send_photo() -> str:
        return _t(
            ru="📷 Отправьте фото",
            uz="📷 Surat yuboring",
        )
