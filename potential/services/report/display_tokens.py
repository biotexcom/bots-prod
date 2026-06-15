"""Bilingual token map for the .xlsx (docs/qa/system/report.md «Display
tokens»). The report renders in the REQUESTING manager's language — every label
goes through `_t(ru=…, uz=…)` and reads the per-request `_lang_var` (set by
LangMiddleware, copied into the asyncio.to_thread build). Icons are identical to
the screens (ActionIcon / status_circle). The Uzbek for medical/action terms is
VERBATIM from the card/list code (`_t` pairs) — Hayz, Koklar, Tahlillar,
1-shifokor, Davolash, 2-shifokor, DIF, Parvoz, Boshqa, Donor — not invented."""

from __future__ import annotations

from libs.i18n import _t
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.models.enums import ProgramType


def column_headers() -> list[str]:
    return [
        _t(ru="Девушка", uz="Qiz"),
        _t(ru="Источник", uz="Manba"),
        _t(ru="Заявка", uz="Ariza"),
        _t(ru="Добавлена", uz="Qo'shilgan"),
        _t(ru="Программа", uz="Dastur"),
        _t(ru="Действие", uz="Harakat"),
        _t(ru="Создано", uz="Yaratilgan"),
        _t(ru="Старт", uz="Boshlanish"),
        _t(ru="День", uz="Kun"),
        _t(ru="Срок", uz="Muddat"),
        _t(ru="Перенос", uz="Ko'chirish"),
        _t(ru="Закрыто", uz="Yopilgan"),
        _t(ru="Статус", uz="Holat"),
        _t(ru="Полный текст", uz="To'liq matn"),
    ]


# Number of detailed-table columns (stable across languages).
COLUMN_COUNT: int = 14


def program_token(program_type: ProgramType | None) -> str:
    match program_type:
        case ProgramType.SURROGATE:
            return _t(ru="🤰 Сурмама", uz="🤰 Surma'ma")
        case ProgramType.SURROGATE_DONOR:
            return _t(ru="🤰🥚 Сурмама + донор", uz="🤰🥚 Surma'ma + donor")
        case ProgramType.DONOR:
            return _t(ru="🥚 Донор", uz="🥚 Donor")
        case None:
            return _t(ru="—", uz="—")


def source_token(source: str | None, *, manually_added: bool = False) -> str:
    if source == "telegram_ad":
        return _t(ru="📣 Реклама Telegram", uz="📣 Reklama Telegram")
    if source == "whatsapp":
        return _t(ru="💬 Реклама WhatsApp", uz="💬 Reklama WhatsApp")
    if manually_added:
        return "—"
    return _t(ru="📞 Обзвон", uz="📞 Obzvon")


def entry_token(disposition: str | None) -> str:
    match disposition:
        case "wants_program":
            return _t(ru="🟢 Хочет в программу", uz="🟢 Dasturga xohlaydi")
        case "thinking":
            return _t(ru="💬 Думает", uz="💬 O'ylayapti")
        case "manually_added":
            return _t(ru="➕ Добавлена вручную", uz="➕ Qo'lda qo'shilgan")
        case _:
            return _t(ru="🆕 нет действий", uz="🆕 harakat yo'q")


def reentry_tag() -> str:
    return _t(ru="повторно", uz="qayta")


# Action WORD per icon (the icon is prepended). Uzbek VERBATIM from the
# card/list `_t` pairs (render/*_line.py + sub-card menus).
def _action_word(icon: ActionIcon) -> str:
    match icon:
        case ActionIcon.PERIOD:
            return _t(ru="Месячные", uz="Hayz")
        case ActionIcon.COKE:
            return _t(ru="КОК", uz="Koklar")
        case ActionIcon.ANALYSES:
            return _t(ru="Анализы", uz="Tahlillar")
        case ActionIcon.DOCTOR_1ST:
            return _t(ru="Врач 1", uz="1-shifokor")
        case ActionIcon.TREATMENT:
            return _t(ru="Лечение", uz="Davolash")
        case ActionIcon.DOCTOR_2ND:
            return _t(ru="Врач 2 (донор)", uz="2-shifokor (donor)")
        case ActionIcon.OTHER:
            return _t(ru="Другое", uz="Boshqa")
        case ActionIcon.DIF:
            return _t(ru="ДИФ-инъекция", uz="DIF in'ektsiya")
        case ActionIcon.FLIGHT:
            return _t(ru="Вылет", uz="Parvoz")


def action_label(
    icon: ActionIcon, *, repeat: bool = False, supplement: bool = False
) -> str:
    word = _action_word(icon)
    if repeat:
        word = f"{word} ({_t(ru='повтор', uz='qayta')})"
    elif supplement:
        suffix = _t(ru="дополнение", uz="qo'shimcha")
        word = f"{word} ({suffix})"
    return f"{icon.value} {word}"


def subrow_reschedule() -> str:
    return _t(ru="↳ перенос", uz="↳ ko'chirish")


def subrow_extension() -> str:
    return _t(ru="↳ продление", uz="↳ uzaytirish")


def is_emphasis_action(action: str) -> bool:
    """True for a redo/change step — a `↳` reschedule/extension, or an action
    with a (repeat)/(supplement) suffix — bolded in the report so the manager
    sees the step was redone or changed."""
    repeat = _t(ru="повтор", uz="qayta")
    supplement = _t(ru="дополнение", uz="qo'shimcha")
    return (
        action.startswith("↳") or f"({repeat})" in action or f"({supplement})" in action
    )


def exit_archive() -> str:
    return _t(ru="🗑 Архив", uz="🗑 Arxiv")


def exit_to_calling() -> str:
    return _t(ru="↩️ В обзвон", uz="↩️ Obzvonga")


def exit_reassigned() -> str:
    return _t(ru="🔄 Передана", uz="🔄 O'tkazilgan")


def idle_action_label() -> str:
    # An idle girl gets this as her own trailing action row (owner decision).
    return _t(ru="💤 Простаивает", uz="💤 Bo'sh turibdi")


DASH: str = "—"


# --- Summary-sheet titles + column headers (all bilingual) ---


def summary_sheet_title() -> str:
    return _t(ru="📊 Сводка", uz="📊 Hisobot")


def failures_sheet_title() -> str:
    return _t(ru="📊 Сбои", uz="📊 Nosozliklar")


def exits_sheet_title() -> str:
    return _t(ru="📊 Выход", uz="📊 Chiqish")


def sources_sheet_title() -> str:
    return _t(ru="📊 Источники", uz="📊 Manbalar")


def programs_sheet_title() -> str:
    return _t(ru="📊 Программы", uz="📊 Dasturlar")


def manager_col() -> str:
    return _t(ru="Менеджер", uz="Menejer")


def entered_col() -> str:
    return _t(ru="Зашло", uz="Kirdi")


def left_col() -> str:
    return _t(ru="Ушло", uz="Ketdi")


def conv_col() -> str:
    return _t(ru="Конв.", uz="Konv.")


def total_row() -> str:
    return _t(ru="Итого", uz="Jami")


# Single source for the «flew» column label (reused by the Воронка funnel
# header map in summary_tables, so the RU key + UZ never drift apart).
FLEW_RU: str = "🛫 улетели"
FLEW_UZ: str = "🛫 uchib ketdi"


def flew_col() -> str:
    return _t(ru=FLEW_RU, uz=FLEW_UZ)


def source_col() -> str:
    return _t(ru="Источник", uz="Manba")
