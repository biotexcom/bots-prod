"""Batch list window templates."""

from dataclasses import dataclass

from libs.core.i18n import _t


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
    def btn_new_batch() -> str:
        return _t(
            ru="🔄 Новый список",
            uz="🔄 Yangi ro'yxat",
        )

    @staticmethod
    def must_process_all_first() -> str:
        return _t(
            ru="⚠️ Сначала обработай все контакты",
            uz="⚠️ Avval barcha kontaktlarni qayta ishlang",
        )

    @staticmethod
    def obzvon_locked() -> str:
        """Toast shown when the obzvon is locked by the potential-roster gate."""
        return _t(
            ru=(
                "⚠️ В Потенциальных есть девушки без задачи. "
                "Назначь действие — и обзвон разблокируется"
            ),
            uz=(
                "⚠️ Potensiallarda vazifasiz qizlar bor. "
                "Harakat tayinlang — qo'ng'iroq ochiladi"
            ),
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
    def phone_call_in_progress(manager_name: str) -> str:
        """A call is running on her RIGHT NOW — do not touch her."""
        return _t(
            ru=f"📞 Ей сейчас звонит {manager_name} — попробуй через пару минут",
            uz=(
                f"📞 Unga hozir {manager_name} qo'ng'iroq qilyapti"
                f" — bir necha daqiqadan keyin urinib ko'ring"
            ),
        )

    @staticmethod
    def phone_in_program() -> str:
        """She is IN the program — adopting her would silently pull her out."""
        return _t(ru="✅ Она уже в программе", uz="✅ U allaqachon dasturda")

    @staticmethod
    def phone_free() -> str:
        return _t(ru="✅ Номер свободен", uz="✅ Raqam bo'sh")

    @staticmethod
    def phone_invalid() -> str:
        return _t(ru="⚠️ Неверный номер", uz="⚠️ Noto'g'ri raqam")

    @staticmethod
    def phone_unsupported_country() -> str:
        from libs.core.phone import SUPPORTED_COUNTRY_FLAGS

        return _t(
            ru=(
                f"⚠️ Этот код страны не поддерживается.\n"
                f"Доступны: {SUPPORTED_COUNTRY_FLAGS}"
            ),
            uz=(
                f"⚠️ Bu davlat kodi qo'llab-quvvatlanmaydi.\n"
                f"Mavjud: {SUPPORTED_COUNTRY_FLAGS}"
            ),
        )

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def btn_create_contact() -> str:
        return _t(ru="➕ Создать анкету", uz="➕ Anketa yaratish")
