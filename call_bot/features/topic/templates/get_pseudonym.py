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
            ru="⚠️ Псевдоним: 3-50 символов, только буквы, цифры, пробелы и дефис",
            uz="⚠️ Taxallus: 3-50 belgi, faqat harflar, raqamlar, bo'sh joy va tire",
        )

    @staticmethod
    def send_text() -> str:
        return _t(
            ru="Введите текст",
            uz="Matn kiriting",
        )
