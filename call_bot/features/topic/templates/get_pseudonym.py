"""Get pseudonym templates — step 3 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetPseudonymTemplates:
    """Pseudonym entry messages."""

    @staticmethod
    def ask_pseudonym() -> str:
        return _t(ru="Введите псевдоним (имя для отображения, 3-50 символов)")

    @staticmethod
    def invalid_pseudonym() -> str:
        return _t(ru="⚠️ Псевдоним: 3-50 символов, только буквы, цифры, пробелы и дефис")

    @staticmethod
    def send_text() -> str:
        return _t(ru="Введите текст")
