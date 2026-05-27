"""Batch list window templates."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class BatchListTemplates:
    """Texts for batch list window."""

    @staticmethod
    def batch_header(*, count: int, processed: int) -> str:
        return _t(
            ru=f"\U0001f4cb Контакты для обзвона ({processed}/{count} обработано):",
            uz=(
                f"\U0001f4cb Qo'ng'iroq uchun kontaktlar"
                f" ({processed}/{count} qayta ishlangan):"
            ),
        )

    @staticmethod
    def batch_empty() -> str:
        return _t(
            ru="\u2705 Нет контактов для обзвона. Все контакты обработаны!",
            uz=(
                "\u2705 Qo'ng'iroq uchun kontaktlar yo'q."
                " Barcha kontaktlar qayta ishlangan!"
            ),
        )

    @staticmethod
    def status_icon(unitalk_state: str | None) -> str:
        """Map unitalk_state to status emoji.

        ⬜ — not called yet (unitalk_state is None)
        ✅ — reached (ANSWER)
        📵 — not reached (NOANSWER/BUSY/FAIL/WRONG_PHONE/unknown)
        """
        if unitalk_state is None:
            return "\u2b1c"
        if unitalk_state == "ANSWER":
            return "\u2705"
        return "\U0001f4f5"

    @staticmethod
    def batch_no_free_contacts() -> str:
        return _t(
            ru="📋 Контакты для обзвона\n\nСвободных контактов нет",
            uz="📋 Qo'ng'iroq uchun kontaktlar\n\nBo'sh kontaktlar yo'q",
        )

    @staticmethod
    def btn_refresh_batch() -> str:
        return _t(ru="🔄 Обновить", uz="🔄 Yangilash")

    @staticmethod
    def btn_new_batch() -> str:
        return _t(
            ru="🔄 Новый список",
            uz="🔄 Yangi ro'yxat",
        )

    @staticmethod
    def btn_add_contact() -> str:
        return _t(ru="➕ Добавить анкету", uz="➕ Anketa qo'shish")

    @staticmethod
    def phone_prompt() -> str:
        return _t(
            ru="📱 Введите номер телефона",
            uz="📱 Telefon raqamini kiriting",
        )

    @staticmethod
    def phone_taken(manager_name: str) -> str:
        return _t(
            ru=f"⚠️ Закреплён за {manager_name}",
            uz=f"⚠️ {manager_name} ga biriktirilgan",
        )

    @staticmethod
    def phone_own() -> str:
        return _t(
            ru="✅ Она уже в твоём списке",
            uz="✅ U allaqachon sizning ro'yxatingizda",
        )

    @staticmethod
    def phone_free() -> str:
        return _t(ru="✅ Номер свободен", uz="✅ Raqam bo'sh")

    @staticmethod
    def phone_no_plus() -> str:
        return _t(
            ru="⚠️ Номер должен начинаться с +", uz="⚠️ Raqam + bilan boshlanishi kerak"
        )

    @staticmethod
    def phone_not_digits() -> str:
        return _t(ru="⚠️ После + только цифры", uz="⚠️ + dan keyin faqat raqamlar")

    @staticmethod
    def phone_wrong_length() -> str:
        return _t(ru="⚠️ Номер от 10 до 15 цифр", uz="⚠️ Raqam 10 dan 15 gacha raqam")

    @staticmethod
    def phone_invalid_country() -> str:
        return _t(
            ru="⚠️ Номер не существует для этой страны",
            uz="⚠️ Bu mamlakat uchun raqam mavjud emas",
        )

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def btn_create_contact() -> str:
        return _t(ru="➕ Создать анкету", uz="➕ Anketa yaratish")
