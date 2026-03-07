"""Get email templates — step 4 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetEmailTemplates:
    """Email entry messages."""

    @staticmethod
    def ask_email() -> str:
        return _t(
            ru="Введите email менеджера",
            uz="Menejerning email manzilini kiriting",
        )

    @staticmethod
    def invalid_email() -> str:
        return _t(
            ru="⚠️ Неверный формат email, попробуйте ещё раз",
            uz="⚠️ Email formati noto'g'ri, qaytadan urinib ko'ring",
        )

    @staticmethod
    def trainee_saved() -> str:
        return _t(
            ru="✅ Стажёр сохранён",
            uz="✅ Stajyor saqlandi",
        )

    @staticmethod
    def send_text() -> str:
        return _t(
            ru="Введите текст",
            uz="Matn kiriting",
        )
