"""Get email templates — step 4 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetEmailTemplates:
    """Email entry messages."""

    @staticmethod
    def ask_email() -> str:
        return _t(ru="Введите email менеджера")

    @staticmethod
    def invalid_email() -> str:
        return _t(ru="⚠️ Неверный формат email, попробуйте ещё раз")

    @staticmethod
    def send_text() -> str:
        return _t(ru="Введите текст")
