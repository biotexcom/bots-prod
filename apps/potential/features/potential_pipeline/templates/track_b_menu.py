"""S32: submenu 🧪🥼🤒 button labels."""

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class TrackBMenuTemplates:
    @staticmethod
    def btn_analyses() -> str:
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

    @staticmethod
    def btn_doctor_1st() -> str:
        return _t(ru="🥼 1-й врач", uz="🥼 1-shifokor")

    @staticmethod
    def btn_treatment() -> str:
        return _t(ru="🤒 Лечение", uz="🤒 Davolash")

    @staticmethod
    def btn_doctor_2nd() -> str:
        return _t(ru="🥼🥼 2-й врач", uz="🥼🥼 2-shifokor")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def popup_treatment_not_active() -> str:
        return _t(
            ru="⚠️ Лечение назначает только врач",
            uz="⚠️ Davolashni faqat shifokor belgilaydi",
        )
