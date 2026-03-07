"""Get pseudonym templates — step 3 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetPseudonymTemplates:
    """Pseudonym entry messages."""

    @staticmethod
    def ask_pseudonym() -> str:
        return _t(
            ru="Введите псевдоним (имя для отображения, 3-50 символов)",
            uz="Taxallus kiriting (ko'rsatish uchun ism, 3-50 belgi)",
        )

    @staticmethod
    def invalid_pseudonym() -> str:
        return _t(
            ru="⚠️ Псевдоним должен быть от 3 до 50 символов",
            uz="⚠️ Taxallus 3 dan 50 belgigacha bo'lishi kerak",
        )

    @staticmethod
    def send_text() -> str:
        return _t(
            ru="Введите текст",
            uz="Matn kiriting",
        )
