"""Owner-facing Russian token map for the .xlsx (manager-pipeline-report.md
«Display tokens»). The report renders in Russian; icons are identical to the
screens (ActionIcon / status_circle), labels come from here. Program RU labels
mirror render/header.py::_program_label so they cannot drift (FIX #1 adds pure
🥚 Донор). No Cyrillic outside this owner-facing report layer is invented —
every string here is the «Display tokens» table verbatim."""

from __future__ import annotations

from potential.features.potential_pipeline.render.action_icon import ActionIcon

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

# RU action labels (manager-pipeline-report.md «Display tokens»; icons VERBATIM
# from ActionIcon so they match the card/list 1:1).
_ACTION_WORD_RU: dict[ActionIcon, str] = {
    ActionIcon.PERIOD: "Месячные",
    ActionIcon.COKE: "КОК",
    ActionIcon.ANALYSES: "Анализы",
    ActionIcon.DOCTOR_1ST: "Врач 1",
    ActionIcon.TREATMENT: "Лечение",
    ActionIcon.DOCTOR_2ND: "Врач 2 (донор)",
    ActionIcon.OTHER: "Другое",
    ActionIcon.DIF: "ДИФ-инъекция",
    ActionIcon.FLIGHT: "Вылет",
}


def action_label_ru(
    icon: ActionIcon, *, repeat: bool = False, supplement: bool = False
) -> str:
    word = _ACTION_WORD_RU[icon]
    if repeat:
        word = f"{word} (повтор)"
    elif supplement:
        word = f"{word} (дополнение)"
    return f"{icon.value} {word}"


# Sub-row + exit-row labels (manager-pipeline-report.md «Action» catalog).
SUBROW_RESCHEDULE_RU: str = "↳ перенос"
SUBROW_EXTENSION_RU: str = "↳ продление"
EXIT_ARCHIVE_RU: str = "🗑 Архив"
EXIT_TO_CALLING_RU: str = "↩️ В обзвон"
EXIT_REASSIGNED_RU: str = "🔄 Передана"
FLAG_IDLE_RU: str = "💤"
FLAG_BROKEN_RU: str = "🛠"
DASH: str = "—"
