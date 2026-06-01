"""Disposition button texts — RU + UZ."""

from collections.abc import Callable
from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class DispositionTemplates:
    """Texts for disposition buttons after call result."""

    # --- ANSWER disposition buttons (6) ---

    @staticmethod
    def btn_wants_program() -> str:
        return _t(ru="🟢 Хочет в программу", uz="🟢 Dasturga xohlaydi")

    @staticmethod
    def btn_thinking() -> str:
        return _t(ru="💬 Интересно, думает", uz="💬 Qiziqarli, o'ylayapti")

    @staticmethod
    def btn_rejected() -> str:
        return _t(ru="👎 Не интересно", uz="👎 Qiziq emas")

    @staticmethod
    def btn_wrong_gender() -> str:
        return _t(ru="👨 Мужчина", uz="👨 Erkak")

    @staticmethod
    def btn_not_talked() -> str:
        return _t(ru="🔁 Не поговорили", uz="🔁 Gaplashmadik")

    @staticmethod
    def btn_no_audio() -> str:
        return _t(ru="🔇 Ничего не слышно", uz="🔇 Hech narsa eshitilmaydi")

    # --- NOT REACHED disposition buttons (7) ---

    @staticmethod
    def btn_no_answer() -> str:
        return _t(ru="🔔 Гудки, не берёт", uz="🔔 Javob bermayapti")

    @staticmethod
    def btn_busy() -> str:
        return _t(ru="☎️ Занято", uz="☎️ Band")

    @staticmethod
    def btn_phone_off() -> str:
        return _t(ru="📴 Абонент выключен", uz="📴 Abonent o'chirilgan")

    @staticmethod
    def btn_unavailable() -> str:
        return _t(ru="⏳ Абонент недоступен", uz="⏳ Abonent mavjud emas")

    @staticmethod
    def btn_blocked() -> str:
        return _t(ru="🔒 Номер заблокирован", uz="🔒 Raqam bloklangan")

    @staticmethod
    def btn_not_exists() -> str:
        return _t(ru="🚫 Номер не существует", uz="🚫 Raqam mavjud emas")

    @staticmethod
    def btn_wrong_number() -> str:
        return _t(ru="❌ Неправильно набранный номер", uz="❌ Noto'g'ri raqam")

    # --- Alerts ---

    @staticmethod
    def no_email_alert() -> str:
        return _t(
            ru="Нет email, обратитесь к менеджеру",
            uz="Email yo'q, menejerga murojaat qiling",
        )

    @staticmethod
    def sheets_created() -> str:
        return _t(ru="📊 Таблица создана", uz="📊 Jadval yaratildi")

    @staticmethod
    def pipeline_error() -> str:
        """Shown when the atomic pipeline-entry transaction fails."""
        return _t(
            ru="Что-то пошло не так, попробуйте позже. Менеджер уведомлён.",
            uz="Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi.",
        )

    # --- Selected disposition display text ---

    @staticmethod
    def selected_text(disposition: str) -> str:
        """Map disposition value to display text for the card."""
        fn = _SELECTED_TEXT.get(disposition)
        return fn() if fn else disposition

    @staticmethod
    def sheets_potential_icon(disposition: str) -> str:
        """Emoji-only for Google Sheets 'Потенциальные' Qaror column."""
        return _SHEETS_POTENTIAL_ICON.get(disposition, "❓")


_SHEETS_POTENTIAL_ICON: dict[str, str] = {
    "wants_program": "🟢",
    "thinking": "💬",
    "manually_added": "➕",
}

_SELECTED_TEXT: dict[str, Callable[[], str]] = {
    "wants_program": DispositionTemplates.btn_wants_program,
    "thinking": DispositionTemplates.btn_thinking,
    "rejected": DispositionTemplates.btn_rejected,
    "wrong_gender": DispositionTemplates.btn_wrong_gender,
    "not_talked": DispositionTemplates.btn_not_talked,
    "no_audio": DispositionTemplates.btn_no_audio,
    "no_answer": DispositionTemplates.btn_no_answer,
    "busy": DispositionTemplates.btn_busy,
    "phone_off": DispositionTemplates.btn_phone_off,
    "unavailable": DispositionTemplates.btn_unavailable,
    "blocked": DispositionTemplates.btn_blocked,
    "not_exists": DispositionTemplates.btn_not_exists,
    "wrong_number": DispositionTemplates.btn_wrong_number,
}
