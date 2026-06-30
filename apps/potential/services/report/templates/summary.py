"""Bilingual summary-sheet titles + column labels for the .xlsx
(docs/system/apps/qa/report.md §«The build pipeline»). Dataclass-template style per
templates.md CRITICAL #2/#3 — every label goes through `_t(ru=…, uz=…)`."""

from __future__ import annotations

from dataclasses import dataclass

from apps.potential.services.report.enums import (
    ExitColumn,
    FailureColumn,
    FunnelColumn,
    ProgramColumn,
)
from libs.core.i18n import _t

# Single source for the «flew» column label (reused by the Воронка funnel header
# map in summary_tables, so the RU key + UZ never drift apart).
FLEW_RU: str = "🛫 улетели"
FLEW_UZ: str = "🛫 uchib ketdi"

# ONE source per summary column → its (RU, UZ) header. Emoji-only columns are
# identical in both languages; only the worded failure columns carry a real UZ
# pair (VERBATIM from the card/list code — Mos emas, Davolanmadi …).
_FUNNEL_LABELS: dict[FunnelColumn, tuple[str, str]] = {
    FunnelColumn.NEW: ("🆕", "🆕"),
    FunnelColumn.BOOKMARK: ("🔖", "🔖"),
    FunnelColumn.PERIOD: ("🌙", "🌙"),
    FunnelColumn.COKE: ("💊", "💊"),
    FunnelColumn.ANALYSES: ("🧪", "🧪"),
    FunnelColumn.TREATMENT: ("🤒", "🤒"),
    FunnelColumn.DOCTOR_1: ("🥼", "🥼"),
    FunnelColumn.DOCTOR_2: ("🥼🥼", "🥼🥼"),
    FunnelColumn.DIF: ("💉", "💉"),
    FunnelColumn.FLIGHT_RESCHED: ("✈️", "✈️"),
    FunnelColumn.FLOWN: (FLEW_RU, FLEW_UZ),
}
_FAILURE_LABELS: dict[FailureColumn, tuple[str, str]] = {
    FailureColumn.CANCELLED: ("🔖 Отменено", "🔖 Bekor qilindi"),
    FailureColumn.PERIOD_REFUSED: ("🌙 Отказ", "🌙 Rad etdi"),
    FailureColumn.COKE_STOPPED: ("💊 Перестала", "💊 To'xtatdi"),
    FailureColumn.NO_SHOW: ("🧪 Не пришла", "🧪 Kelmadi"),
    FailureColumn.NOT_TREATED: ("🤒 Не лечилась", "🤒 Davolanmadi"),
    FailureColumn.REJECTED: ("🥼 Не подходит", "🥼 Mos emas"),
    FailureColumn.DONOR_REJECTED: ("🥼🥼 Не подходит (донор)", "🥼🥼 Mos emas (donor)"),
    FailureColumn.DIF_SKIPPED: ("💉 Не уколола", "💉 Ukol qilmadi"),
    FailureColumn.NOT_FLOWN: ("✈️ Не улетела", "✈️ Uchmadi"),
}
# ExitColumn.LEFT is the single source for «Ушло» (left_col delegates here).
_EXIT_LABELS: dict[ExitColumn, tuple[str, str]] = {
    ExitColumn.LEFT: ("Ушло", "Ketdi"),
    ExitColumn.ARCHIVED: ("🗑 архив", "🗑 arxiv"),
    ExitColumn.RETURNED: ("↩️ в обзвон", "↩️ obzvonga"),
    ExitColumn.REASSIGNED: (
        "🔄 передано (не потеря)",
        "🔄 o'tkazildi (yo'qotish emas)",
    ),
}
_PROGRAM_LABELS: dict[ProgramColumn, tuple[str, str]] = {
    ProgramColumn.SURROGATE: ("🤰 Сурмама", "🤰 Surma'ma"),
    ProgramColumn.DONOR: ("🥚 Донор", "🥚 Donor"),
    ProgramColumn.SURROGATE_DONOR: ("🤰🥚 Сурмама + донор", "🤰🥚 Surma'ma + donor"),
    ProgramColumn.NONE: ("— не выбрана", "— tanlanmagan"),
}


@dataclass(frozen=True, slots=True)
class SummaryTemplates:
    @staticmethod
    def summary_sheet_title() -> str:
        return _t(ru="📊 Сводка", uz="📊 Hisobot")

    @staticmethod
    def failures_sheet_title() -> str:
        return _t(ru="📊 Сбои", uz="📊 Nosozliklar")

    @staticmethod
    def exits_sheet_title() -> str:
        return _t(ru="📊 Выход", uz="📊 Chiqish")

    @staticmethod
    def sources_sheet_title() -> str:
        return _t(ru="📊 Источники", uz="📊 Manbalar")

    @staticmethod
    def programs_sheet_title() -> str:
        return _t(ru="📊 Программы", uz="📊 Dasturlar")

    @staticmethod
    def manager_col() -> str:
        return _t(ru="Менеджер", uz="Menejer")

    @staticmethod
    def entered_col() -> str:
        return _t(ru="Зашло", uz="Kirdi")

    @staticmethod
    def left_col() -> str:
        return SummaryTemplates.exit_label(ExitColumn.LEFT)

    @staticmethod
    def conv_col() -> str:
        return _t(ru="Конв.", uz="Konv.")

    @staticmethod
    def total_row() -> str:
        return _t(ru="Итого", uz="Jami")

    @staticmethod
    def flew_col() -> str:
        return _t(ru=FLEW_RU, uz=FLEW_UZ)

    @staticmethod
    def source_col() -> str:
        return _t(ru="Источник", uz="Manba")

    @staticmethod
    def idle_label() -> str:
        # 💤 idle is a STANDALONE counts label, not a FunnelColumn (a member
        # would add a 💤 column to the Excel funnel). Emoji-only — the bot
        # renders 💤 with no word (idle_line.py), so RU == UZ.
        return _t(ru="💤", uz="💤")

    @staticmethod
    def funnel_label(col: FunnelColumn) -> str:
        ru, uz = _FUNNEL_LABELS[col]
        return _t(ru=ru, uz=uz)

    @staticmethod
    def failure_label(col: FailureColumn) -> str:
        ru, uz = _FAILURE_LABELS[col]
        return _t(ru=ru, uz=uz)

    @staticmethod
    def exit_label(col: ExitColumn) -> str:
        ru, uz = _EXIT_LABELS[col]
        return _t(ru=ru, uz=uz)

    @staticmethod
    def program_label(col: ProgramColumn) -> str:
        ru, uz = _PROGRAM_LABELS[col]
        return _t(ru=ru, uz=uz)
