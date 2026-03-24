"""Contact card window templates — card text, call results, errors, buttons."""

from collections.abc import Callable
from dataclasses import dataclass

from libs.i18n import _t

_CARD_HEADER_RU = "\U0001f4cb Карточка контакта"
_CARD_HEADER_UZ = "\U0001f4cb Kontakt kartasi"


@dataclass(frozen=True, slots=True)
class ContactCardTemplates:
    """Texts for contact card window."""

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
        lines.append(f"\U0001f4de <code>{phone}</code>")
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

    # --- Call status ---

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
        return _CALL_ERROR_MAP.get(error, ContactCardTemplates.call_error_generic)()

    # --- Call results ---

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
    def call_result_exhausted() -> str:
        return _t(
            ru="\U0001f4f5 Не дозвонилась, переходите к следующему",
            uz="\U0001f4f5 Javob bermadi, keyingisiga o'ting",
        )

    @staticmethod
    def call_result_text(*, unitalk_state: str, seconds_talk: int) -> str:
        """Format call result for display on contact card."""
        if unitalk_state == "ANSWER":
            return ContactCardTemplates.call_result_reached(seconds_talk=seconds_talk)
        if unitalk_state == "BUSY":
            return ContactCardTemplates.call_result_busy()
        if unitalk_state == "NOANSWER":
            return ContactCardTemplates.call_result_no_answer()
        if unitalk_state == "FAIL":
            return ContactCardTemplates.call_result_fail()
        if unitalk_state == "WRONG_PHONE":
            return ContactCardTemplates.call_error_wrong_phone()
        return ContactCardTemplates.call_result_unknown()

    # --- Buttons ---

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


_CALL_ERROR_MAP: dict[str, Callable[[], str]] = {
    "sip_not_found": ContactCardTemplates.call_error_no_sip,
    "sip_busy": ContactCardTemplates.call_error_sip_busy,
    "wrong_phone": ContactCardTemplates.call_error_wrong_phone,
    "api_down": ContactCardTemplates.call_error_generic,
}
