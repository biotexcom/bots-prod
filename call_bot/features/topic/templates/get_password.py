"""Get password templates — step 5 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetPasswordTemplates:
    """Password entry messages."""

    @staticmethod
    def ask_password() -> str:
        return _t(ru="Введите пароль для стажёра")

    @staticmethod
    def invalid_password() -> str:
        return _t(ru="⚠️ Пароль должен быть от 4 до 100 символов")

    @staticmethod
    def send_text() -> str:
        return _t(ru="Введите текст")
