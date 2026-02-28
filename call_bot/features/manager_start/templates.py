"""Manager start templates — bilingual instruction text."""

from dataclasses import dataclass

from call_bot.i18n import _t


@dataclass(frozen=True, slots=True)
class ManagerStartTemplates:
    """Texts for /start flow. Bilingual via _t()."""

    @staticmethod
    def instruction() -> str:
        return _t(
            ru=(
                "Добро пожаловать! Нажмите кнопку ниже, "
                "чтобы получить список контактов для обзвона."
            ),
            uz=(
                "Xush kelibsiz! Qo'ng'iroq uchun kontaktlar "
                "ro'yxatini olish uchun quyidagi tugmani bosing."
            ),
        )
