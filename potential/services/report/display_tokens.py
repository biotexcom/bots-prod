"""Owner-facing Russian token map for the .xlsx (manager-pipeline-report.md
«Display tokens»). The report renders in Russian; icons are identical to the
screens (ActionIcon / status_circle), labels come from here. Program RU labels
mirror render/header.py::_program_label so they cannot drift (FIX #1 adds pure
🥚 Донор). No Cyrillic outside this owner-facing report layer is invented —
every string here is the «Display tokens» table verbatim."""

from __future__ import annotations

COLUMN_HEADERS_RU: list[str] = [
    "Девушка", "Источник", "Заявка", "Добавлена", "Программа", "Действие",
    "Создано", "Старт", "День", "Срок", "Перенос", "Закрыто", "Статус",
    "Полный текст",
]

# Summary-sheet table titles + their column headers (Display tokens «Excel sheets
# + summary tables», funnel order with ✈️ Вылет LAST per decision 2).
SUMMARY_SHEET_TITLE_RU: str = "📊 Сводка"
FUNNEL_TITLE_RU: str = "Воронка"
FAILURES_TITLE_RU: str = "Сбои на этапах"
EXITS_TITLE_RU: str = "Выход → причина"
SOURCES_TITLE_RU: str = "Источник → конверсия"
PROGRAMS_TITLE_RU: str = "Программы"

MANAGER_COL_RU: str = "Менеджер"
ENTERED_COL_RU: str = "Зашло"
LEFT_COL_RU: str = "Ушло"
CONV_COL_RU: str = "Конв."
TOTAL_ROW_RU: str = "Итого"


def program_token_ru(program_type: str | None) -> str:
    match program_type:
        case "surrogate":
            return "🤰 Сурмама"
        case "surrogate_donor":
            return "🤰🥚 Сурмама + донор"
        case "donor":
            return "🥚 Донор"
        case _:
            return "—"


def source_token_ru(source: str | None, *, manually_added: bool = False) -> str:
    if source == "telegram_ad":
        return "📣 Реклама Telegram"
    if source == "whatsapp":
        return "💬 Реклама WhatsApp"
    if manually_added:
        return "—"
    return "📞 Обзвон"


def entry_token_ru(disposition: str | None) -> str:
    match disposition:
        case "wants_program":
            return "🟢 Хочет в программу"
        case "thinking":
            return "💬 Думает"
        case "manually_added":
            return "➕ Добавлена вручную"
        case _:
            return "🆕 нет действий"


# Re-entry tag appended to the Entry cell (manager-pipeline-report.md «Re-entry»).
REENTRY_TAG_RU: str = "повторно"
