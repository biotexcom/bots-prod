"""Manager feature templates — access, content filter, dialog, start."""

from dataclasses import dataclass

from call_bot.i18n import _t

_CARD_HEADER_RU = "\U0001f4cb Карточка контакта"
_CARD_HEADER_UZ = "\U0001f4cb Kontakt kartasi"


@dataclass(frozen=True, slots=True)
class ManagerTemplates:
    """All user-facing texts for the manager feature."""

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
                "1. Нажмите /start — вы получите список из 10 контактов\n"
                "2. Нажмите на номер контакта — откроется анкета\n"
                "3. Нажмите кнопку \U0001f4de — начнётся звонок\n"
                "4. После разговора нажмите «Результат»\n"
                "5. Отметьте: «Дозвонился» или «Не дозвонился»\n"
                "6. Бот вернёт вас к списку\n"
                "7. Когда все контакты обработаны — нажмите «Получить новый список»"
            ),
            uz=(
                "Bot bilan ishlash:\n\n"
                "1. /start bosing — 10 ta kontakt ro\u2018yxati chiqadi\n"
                "2. Kontakt raqamini bosing — anketa ochiladi\n"
                "3. \U0001f4de tugmasini bosing — qo\u2018ng\u2018iroq boshlanadi\n"
                "4. Suhbatdan so\u2018ng «Natija» tugmasini bosing\n"
                "5. Belgilang: «Javob berdi» yoki «Javob bermadi»\n"
                "6. Bot sizni ro\u2018yxatga qaytaradi\n"
                "7. Barcha kontaktlar tugagach — «Yangi ro\u2018yxat olish» bosing"
            ),
        )

    # --- Dialog: batch list ---

    @staticmethod
    def batch_header(*, count: int) -> str:
        return _t(
            ru=f"\U0001f4cb Контакты для обзвона ({count}):",
            uz=f"\U0001f4cb Qo'ng'iroq uchun kontaktlar ({count}):",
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

    # --- Dialog: call result ---

    @staticmethod
    def call_result_saved(*, reached: bool) -> str:
        if reached:
            return _t(
                ru="\u2705 Результат сохранён: Дозвонилась",
                uz="\u2705 Natija saqlandi: Qo'ng'iroqqa javob berdi",
            )
        return _t(
            ru="\u274c Результат сохранён: Не дозвонилась",
            uz="\u274c Natija saqlandi: Qo'ng'iroqqa javob bermadi",
        )

    @staticmethod
    def result_header() -> str:
        return _t(
            ru="\u260e\ufe0f Результат звонка:",
            uz="\u260e\ufe0f Qo'ng'iroq natijasi:",
        )

    # --- Dialog: buttons ---

    @staticmethod
    def btn_call() -> str:
        return _t(ru="\U0001f4de Позвонить", uz="\U0001f4de Qo'ng'iroq qilish")

    @staticmethod
    def btn_result() -> str:
        return _t(ru="\u270d\ufe0f Результат", uz="\u270d\ufe0f Natija")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="\u25c0\ufe0f К списку", uz="\u25c0\ufe0f Ro'yxatga")

    @staticmethod
    def btn_reached() -> str:
        return _t(
            ru="\u2705 Дозвонилась",
            uz="\u2705 Javob berdi",
        )

    @staticmethod
    def btn_not_reached() -> str:
        return _t(
            ru="\u274c Не дозвонилась",
            uz="\u274c Javob bermadi",
        )

    # --- Dialog: status icons ---

    @staticmethod
    def status_icon(call_state: str | None) -> str:
        if call_state is None:
            return "⬜"
        if call_state == "reached":
            return "✅"
        return "❌"

    # --- Dialog: new batch ---

    @staticmethod
    def btn_new_batch() -> str:
        return _t(
            ru="🔄 Новый список",
            uz="🔄 Yangi ro'yxat",
        )
