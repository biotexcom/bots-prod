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

    @staticmethod
    def popup_donor_blocked_age() -> str:
        """fix-3 §4.3: the 🥼🥼 button is painted danger for a donor-blocked
        girl but still opened the dialog — the age arm."""
        return _t(
            ru="Ей больше 31 — донорская программа закрыта",
            uz="U 31 yoshdan katta — donorlik dasturi yopiq",
        )

    @staticmethod
    def popup_donor_blocked_doctor() -> str:
        """fix-3 §4.3: the same gate's other arm — the 2nd doctor already
        rejected her as a donor, and that verdict is medically final."""
        return _t(
            ru="Второй врач отклонил её как донора — программа закрыта",
            uz="Ikkinchi shifokor uni donor sifatida rad etdi — dastur yopiq",
        )
