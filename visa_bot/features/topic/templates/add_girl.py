"""Templates for add girl flow — Russian only."""

from dataclasses import dataclass
from datetime import date

from libs.i18n import _t
from visa_bot.common.date_utils import format_date_full_ru


@dataclass(frozen=True, slots=True)
class AddGirlTemplates:
    """User-facing texts for adding a girl via passport photo."""

    @staticmethod
    def ask_passport_photo() -> str:
        return _t(ru="📸 Загрузите фото первой страницы загранпаспорта")

    @staticmethod
    def processing_photo() -> str:
        return _t(ru="⏳ Обрабатываю фото...")

    @staticmethod
    def girl_added(
        *,
        full_name: str,
        date_of_birth: date,
        passport_number: str,
        valid_until: date,
    ) -> str:
        return _t(
            ru=(
                f"✅ Девушка добавлена:\n"
                f"{full_name}\n"
                f"Дата рождения: {format_date_full_ru(date_of_birth)}\n"
                f"Паспорт: {passport_number}\n"
                f"Действителен до: {format_date_full_ru(valid_until)}"
            ),
        )

    @staticmethod
    def ocr_error(reason: str) -> str:
        return _t(ru=f"❌ Не удалось распознать паспорт:\n{reason}")

    @staticmethod
    def service_unavailable() -> str:
        return _t(
            ru="⚠️ Сервис распознавания временно недоступен.\nПопробуйте через 2 минуты."
        )

    @staticmethod
    def invalid_document() -> str:
        return _t(ru="❌ Отправьте фото или изображение")
