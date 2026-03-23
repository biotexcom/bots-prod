"""Get SIP templates — step 6 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetSipTemplates:
    """SIP line entry messages."""

    @staticmethod
    def ask_sip() -> str:
        return _t(
            ru="Введите SIP-номер стажёра (только цифры)",
            uz="Stajyor SIP raqamini kiriting (faqat raqamlar)",
        )

    @staticmethod
    def invalid_sip() -> str:
        return _t(
            ru="⚠️ SIP должен содержать от 3 до 10 цифр",
            uz="⚠️ SIP 3 dan 10 gacha raqam bo'lishi kerak",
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
