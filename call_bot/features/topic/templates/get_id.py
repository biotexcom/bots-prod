"""Get ID templates — step 1 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetIdTemplates:
    """Telegram ID entry messages."""

    @staticmethod
    def enter_manager_id() -> str:
        return _t(
            ru="Введите Telegram ID менеджера",
            uz="Menejerning Telegram ID sini kiriting",
        )

    @staticmethod
    def invalid_manager_id() -> str:
        return _t(
            ru="⚠️ Неверный формат, введите число",
            uz="⚠️ Noto'g'ri format, raqam kiriting",
        )

    @staticmethod
    def send_text() -> str:
        return _t(
            ru="Введите текст",
            uz="Matn kiriting",
        )
