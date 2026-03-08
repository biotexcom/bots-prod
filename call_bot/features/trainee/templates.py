"""Manager feature templates — access, content filter, dialog, start."""

from collections.abc import Callable
from dataclasses import dataclass

from libs.i18n import _t

_CARD_HEADER_RU = "\U0001f4cb Карточка контакта"
_CARD_HEADER_UZ = "\U0001f4cb Kontakt kartasi"


@dataclass(frozen=True, slots=True)
class ManagerTemplates:
    """All user-facing texts for the trainee feature."""

    # --- Access middleware ---

    @staticmethod
    def no_access() -> str:
        return _t(
            ru="У вас нет доступа",
            uz="Сизда рухсат йўқ",
        )

    @staticmethod
    def deactivated() -> str:
        return _t(
            ru="Ваш доступ отключён",
            uz="Сизнинг рухсатингиз бекор қилинган",
        )

    # --- Content filter middleware ---

    @staticmethod
    def text_only() -> str:
        return _t(
            ru="В этом боте нельзя писать",
            uz="Бу ботда ёзиш мумкин эмас",
        )

    # --- Help handler ---

    @staticmethod
    def help_instruction() -> str:
        return _t(
            ru=(
                "Как работать с ботом:\n\n"
                "1. Нажмите «✅ Понятно» — вы получите список из 10 контактов\n"
                "2. Нажмите кнопку с номером (1–10) — откроется карточка контакта\n"
                "3. Нажмите «📞 Позвонить» — начнётся звонок\n"
                "4. Карточка покажет «Звонок идёт...» — ждите результата\n"
                "5. Результат появится автоматически (до 1 минуты):\n"
                "   • ✅ Дозвонилась — разговор состоялся\n"
                "   • 📵 Не ответил / Занят — можно перезвонить\n"
                "6. Если не ответил — нажмите «🔄 Перезвонить» (одна попытка)\n"
                "7. Если карточка зависла дольше минуты —\n"
                "   нажмите «❗❗❗ Сбросить ожидание»\n"
                "   Появится кнопка «Позвонить» — можно попробовать снова\n"
                "8. Вернитесь к списку — нажмите «◀️ К списку»\n"
                "9. Когда все 10 контактов обработаны —\n"
                "   появится кнопка «🔄 Новый список»\n"
                "   Нажмите — получите следующие 10 контактов\n\n"
                "Не спешите нажимать «Сбросить ожидание» —\n"
                "подождите минуту, результат обычно приходит сам."
            ),
            uz=(
                "Bot bilan ishlash:\n\n"
                "1. «✅ Tushunarli» tugmasini bosing — 10 ta kontakt ro'yxati chiqadi\n"
                "2. Raqam tugmasini bosing (1–10) — kontakt kartasi ochiladi\n"
                "3. «📞 Qo'ng'iroq qilish» bosing — qo'ng'iroq boshlanadi\n"
                "4. Kartada «Qo'ng'iroq davom etmoqda...»"
                " ko'rsatiladi — natijani kuting\n"
                "5. Natija avtomatik chiqadi (1 daqiqagacha):\n"
                "   • ✅ Javob berdi — suhbat bo'ldi\n"
                "   • 📵 Javob bermadi / Band — qayta qo'ng'iroq qilish mumkin\n"
                "6. Javob bermasa — «🔄 Qayta qo'ng'iroq» bosing (bir urinish)\n"
                "7. Karta 1 daqiqadan ko'p qotib qolsa —\n"
                "   «❗❗❗ Kutishni bekor qilish» bosing\n"
                "   «Qo'ng'iroq qilish» tugmasi chiqadi — qayta urinish mumkin\n"
                "8. Ro'yxatga qaytish — «◀️ Ro'yxatga» bosing\n"
                "9. Barcha 10 kontakt tugagach —\n"
                "   «🔄 Yangi ro'yxat» tugmasi chiqadi\n"
                "   Bosing — keyingi 10 kontakt keladi\n\n"
                "«Kutishni bekor qilish» ni shoshilmang —\n"
                "1 daqiqa kuting, natija odatda o'zi keladi."
            ),
        )

    # --- Dialog: batch list ---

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

    # --- Dialog: contact card ---

    @staticmethod
    def contact_not_found() -> str:
        return _t(
            ru="Контакт удалён или не найден",
            uz="Kontakt o'chirilgan yoki topilmadi",
        )

    @staticmethod
    def contact_card(
        *,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> str:
        header = _t(ru=_CARD_HEADER_RU, uz=_CARD_HEADER_UZ)
        lines: list[str] = [header]
        lines.append(f"\U0001f4de {phone}")
        if name is not None:
            lines.append(f"\U0001f464 {name}")
        if city is not None:
            lines.append(f"\U0001f3d9 {city}")
        if age is not None:
            label = _t(ru="Возраст", uz="Yosh")
            lines.append(f"\U0001f382 {label}: {age}")
        if height is not None:
            label = _t(ru="Рост", uz="Bo'y")
            lines.append(f"\U0001f4cf {label}: {height} " + _t(ru="см", uz="sm"))
        if weight is not None:
            label = _t(ru="Вес", uz="Vazn")
            lines.append(f"\u2696\ufe0f {label}: {weight} " + _t(ru="кг", uz="kg"))
        if children_count is not None:
            label = _t(ru="Детей", uz="Bolalar")
            lines.append(f"\U0001f476 {label}: {children_count}")
        if cesarean_count is not None:
            label = _t(ru="Кесарево", uz="Kesarevo")
            lines.append(f"\U0001f3e5 {label}: {cesarean_count}")
        if blood_type is not None:
            label = _t(ru="Группа крови", uz="Qon guruhi")
            lines.append(f"\U0001fa78 {label}: {blood_type}")
        return "\n".join(lines)

    # --- Dialog: call status ---

    @staticmethod
    def call_initiated() -> str:
        return _t(
            ru="📞 Звонок начат...",
            uz="📞 Qo'ng'iroq boshlandi...",
        )

    @staticmethod
    def call_in_progress() -> str:
        return _t(
            ru="📞 Звонок идёт... Ожидайте ответа",
            uz="📞 Qo'ng'iroq davom etmoqda... Javobni kuting",
        )

    @staticmethod
    def call_error_no_sip() -> str:
        return _t(
            ru="⚠️ Сервисная ошибка, починим скоро. Вернитесь через полчаса",
            uz="⚠️ Xizmat xatosi, tez orada tuzatamiz. Yarim soatdan keyin qayting",
        )

    @staticmethod
    def call_error_sip_busy() -> str:
        return _t(
            ru="⚠️ Линия занята, попробуйте через пару минут",
            uz="⚠️ Liniya band, bir necha daqiqadan so'ng urinib ko'ring",
        )

    @staticmethod
    def call_error_wrong_phone() -> str:
        return _t(
            ru="⚠️ Номер неверный, обзванивайте следующих",
            uz="⚠️ Raqam noto'g'ri, keyingilarni qo'ng'iroq qiling",
        )

    @staticmethod
    def call_error_generic() -> str:
        return _t(
            ru="⚠️ Проблемы с телефонией, попробуйте через полчаса",
            uz="⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring",
        )

    @staticmethod
    def call_error_text(error: str) -> str:
        """Map CallError value to display text."""
        return _CALL_ERROR_MAP.get(error, ManagerTemplates.call_error_generic)()

    # --- Dialog: call results ---

    @staticmethod
    def call_result_reached(*, seconds_talk: int) -> str:
        return _t(
            ru=f"✅ Дозвонилась ({seconds_talk} сек)",
            uz=f"✅ Javob berdi ({seconds_talk} sek)",
        )

    @staticmethod
    def call_result_busy() -> str:
        return _t(
            ru="\U0001f4de Абонент занят, перезвоните через пару минут",
            uz=(
                "\U0001f4de Abonent band, bir necha daqiqadan"
                " so\u2018ng qayta qo\u2018ng\u2018iroq qiling"
            ),
        )

    @staticmethod
    def call_result_no_answer() -> str:
        return _t(
            ru="\U0001f4f5 Абонент не ответил, можете перезвонить",
            uz=(
                "\U0001f4f5 Abonent javob bermadi,"
                " qayta qo\u2018ng\u2018iroq qilishingiz mumkin"
            ),
        )

    @staticmethod
    def call_result_fail() -> str:
        return _t(
            ru="\U0001f4f5 Соединение не удалось, можете перезвонить",
            uz=(
                "\U0001f4f5 Ulanish amalga oshmadi,"
                " qayta qo\u2018ng\u2018iroq qilishingiz mumkin"
            ),
        )

    @staticmethod
    def call_result_unknown() -> str:
        return _t(
            ru="\U0001f4f5 Не дозвонилась",
            uz="\U0001f4f5 Javob bermadi",
        )

    @staticmethod
    def call_result_text(*, unitalk_state: str, seconds_talk: int) -> str:
        """Format call result for display on contact card."""
        if unitalk_state == "ANSWER":
            return ManagerTemplates.call_result_reached(seconds_talk=seconds_talk)
        if unitalk_state == "BUSY":
            return ManagerTemplates.call_result_busy()
        if unitalk_state == "NOANSWER":
            return ManagerTemplates.call_result_no_answer()
        if unitalk_state == "FAIL":
            return ManagerTemplates.call_result_fail()
        if unitalk_state == "WRONG_PHONE":
            return ManagerTemplates.call_error_wrong_phone()
        return ManagerTemplates.call_result_unknown()

    # --- Dialog: buttons ---

    @staticmethod
    def btn_call() -> str:
        return _t(ru="\U0001f4de Позвонить", uz="\U0001f4de Qo'ng'iroq qilish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="\u25c0\ufe0f К списку", uz="\u25c0\ufe0f Ro'yxatga")

    @staticmethod
    def btn_retry_call() -> str:
        return _t(
            ru="\U0001f504 Перезвонить",
            uz="\U0001f504 Qayta qo\u2018ng\u2018iroq",
        )

    @staticmethod
    def btn_reset_waiting() -> str:
        return _t(
            ru="❗❗❗ Сбросить ожидание",
            uz="❗❗❗ Kutishni bekor qilish",
        )

    # --- Dialog: status icons ---

    @staticmethod
    def status_icon(unitalk_state: str | None, *, retry_count: int = 0) -> str:
        """Map unitalk_state + retry_count to status emoji.

        ⬜ — not called yet (unitalk_state is None)
        ✅ — reached (ANSWER)
        🔄 — needs retry (NOANSWER/BUSY/FAIL, retry_count=0)
        📵 — not reached, limit exhausted (retry_count>=1, WRONG_PHONE, unknown)
        """
        if unitalk_state is None:
            return "\u2b1c"
        if unitalk_state == "ANSWER":
            return "\u2705"
        if unitalk_state in ("NOANSWER", "BUSY", "FAIL") and retry_count == 0:
            return "\U0001f504"
        return "\U0001f4f5"

    # --- Start protection ---

    @staticmethod
    def start_blocked() -> str:
        return _t(
            ru="\u23f3 Дождитесь результата звонка",
            uz="\u23f3 Qo'ng'iroq natijasini kuting",
        )

    # --- Dialog: onboarding ---

    @staticmethod
    def btn_understood() -> str:
        return _t(
            ru="\u2705 Понятно",
            uz="\u2705 Tushunarli",
        )

    # --- Dialog: new batch ---

    @staticmethod
    def btn_new_batch() -> str:
        return _t(
            ru="🔄 Новый список",
            uz="🔄 Yangi ro'yxat",
        )


_CALL_ERROR_MAP: dict[str, Callable[[], str]] = {
    "sip_not_found": ManagerTemplates.call_error_no_sip,
    "sip_busy": ManagerTemplates.call_error_sip_busy,
    "wrong_phone": ManagerTemplates.call_error_wrong_phone,
    "api_down": ManagerTemplates.call_error_generic,
}
