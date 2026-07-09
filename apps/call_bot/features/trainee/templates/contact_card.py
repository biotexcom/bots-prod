"""Contact card window templates — card text, call results, errors, buttons."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from apps.call_bot.models.enums import CallResult
from libs.core.i18n import _t

if TYPE_CHECKING:
    from apps.call_bot.models.contact_phone import ContactPhone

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
    def contact_card(  # noqa: PLR0913
        *,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: int | None,
        blood_type: str | None,
        phones: list[ContactPhone] | None = None,
    ) -> str:
        from libs.templates.anketa_block import format_anketa_block

        return format_anketa_block(
            title=_t(ru=_CARD_HEADER_RU, uz=_CARD_HEADER_UZ),
            name=name,
            city=city,
            age=age,
            height=height,
            weight=weight,
            children_count=children_count,
            cesarean_count=cesarean_count,
            blood_type=blood_type,
            phones=phones,
        )

    # --- Call status ---

    @staticmethod
    def call_initiated() -> str:
        return _t(
            ru="📞 Звонок начат...",
            uz="📞 Qo'ng'iroq boshlandi...",
        )

    @staticmethod
    def wrong_phone_trashed() -> str:
        return _t(
            ru="Неверный номер — контакт перемещён в корзину",
            uz="Notoʻgʻri raqam — kontakt savatga koʻchirildi",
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
            ru="🛑 Ваш SIP номер не работает",
            uz="🛑 Sizning SIP raqamingiz ishlamayapti",
        )

    @staticmethod
    def call_error_sip_busy() -> str:
        return _t(
            ru=(
                "🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша "
                "линия и стоит статус «В сети»"
            ),
            uz=(
                "🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani "
                "va «Tarmoqda» holati turganini tekshiring"
            ),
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
    def call_result_not_reached() -> str:
        return _t(
            ru="📞 Не дозвонилась",
            uz="📞 Bog'lana olmadi",
        )

    @staticmethod
    def call_result_nomoney() -> str:
        return _t(
            ru="🛑 Деньги закончились, пополните баланс",
            uz="🛑 Pul tugadi, balansni to'ldiring",
        )

    @staticmethod
    def call_result_busyout() -> str:
        return _t(
            ru="⚠️ Все линии заняты, попробуйте позже",
            uz="⚠️ Barcha liniyalar band, keyinroq urinib ko'ring",
        )

    @staticmethod
    def call_result_dead_number() -> str:
        return _t(
            ru="❌ Номер не существует или не обслуживается",
            uz="❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi",
        )

    @staticmethod
    def call_result_unknown() -> str:
        return _t(
            ru="⚠️ Неизвестная ошибка, попробуйте ещё раз",
            uz="⚠️ Noma'lum xato, qaytadan urinib ko'ring",
        )

    @staticmethod
    def call_result_text(
        *,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> str:
        """Map (state, cause) to result text; state-aware fallback for the rest."""
        fn = _RESULT_BY_COMBO.get((unitalk_state, cause))
        if fn:
            return fn(seconds_talk)
        # FAIL/1 was caught by the dict above — the rest of FAIL is not-reached.
        if unitalk_state in _NOT_REACHED_STATES:
            return ContactCardTemplates.call_result_not_reached()
        if unitalk_state == CallResult.ANSWER:
            return ContactCardTemplates.call_result_reached(
                seconds_talk=seconds_talk,
            )
        return ContactCardTemplates.call_result_unknown()

    # --- Buttons ---

    @staticmethod
    def btn_call() -> str:
        return _t(ru="\U0001f4de Позвонить", uz="\U0001f4de Qo'ng'iroq qilish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="\u25c0\ufe0f К списку", uz="\u25c0\ufe0f Ro'yxatga")

    @staticmethod
    def btn_refresh() -> str:
        return _t(ru="🔄 Обновить", uz="🔄 Yangilash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Изменить", uz="✏️ O'zgartirish")

    @staticmethod
    def refresh_too_early() -> str:
        return _t(
            ru="📞 Подождите, звонок ещё идёт",
            uz="📞 Kuting, qo'ng'iroq davom etmoqda",
        )

    @staticmethod
    def refresh_still_calling() -> str:
        return _t(
            ru="📞 Звонок ещё идёт",
            uz="📞 Qo'ng'iroq hali davom etmoqda",
        )

    @staticmethod
    def refresh_api_error() -> str:
        return _t(
            ru="⚠️ Ошибка на стороне телефонии, попробуйте через минуту",
            uz="⚠️ Telefoniya xatosi, bir daqiqadan so'ng urinib ko'ring",
        )

    @staticmethod
    def header_not_reached() -> str:
        return _t(
            ru="<b>📞 Не дозвонилась — выберите причину</b>",
            uz="<b>📞 Bog'lana olmadi — sababni tanlang</b>",
        )

    @staticmethod
    def header_answered(seconds_talk: int) -> str:
        return _t(
            ru=f"<b>✅ Дозвонилась ({seconds_talk} сек)</b>",
            uz=f"<b>✅ Javob berdi ({seconds_talk} sek)</b>",
        )

    @staticmethod
    def section_call_result() -> str:
        return _t(ru="<b>Результат звонка:</b>", uz="<b>Qo'ng'iroq natijasi:</b>")

    @staticmethod
    def section_your_choice() -> str:
        return _t(ru="<b>Выбранный статус:</b>", uz="<b>Tanlangan holat:</b>")


_CALL_ERROR_MAP: dict[str, Callable[[], str]] = {
    "sip_not_found": ContactCardTemplates.call_error_no_sip,
    "sip_busy": ContactCardTemplates.call_error_sip_busy,
    "wrong_phone": ContactCardTemplates.call_error_wrong_phone,
    "api_down": ContactCardTemplates.call_error_generic,
}

type _ResultFn = Callable[[int], str]

# Special combos only; every other NOANSWER/BUSY/FAIL falls to the state-aware
# fallback in call_result_text (obzvon-1 §4.1). FAIL/1 is the ONLY auto-trash text.
_RESULT_BY_COMBO: dict[tuple[str, int | None], _ResultFn] = {
    ("ANSWER", 16): lambda sec: ContactCardTemplates.call_result_reached(
        seconds_talk=sec,
    ),
    ("FAIL", 1): lambda _: ContactCardTemplates.call_result_dead_number(),
    ("NOMONEY", 16): lambda _: ContactCardTemplates.call_result_nomoney(),
    ("BUSYOUT", 16): lambda _: ContactCardTemplates.call_result_busyout(),
}

_NOT_REACHED_STATES: frozenset[CallResult] = frozenset(
    {CallResult.NOANSWER, CallResult.BUSY, CallResult.FAIL}
)
