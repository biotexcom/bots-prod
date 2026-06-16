"""Bilingual summary-sheet titles + column labels for the .xlsx
(docs/qa/system/report.md «Sheet 1»). Dataclass-template style per templates.md
CRITICAL #2/#3 — every label goes through `_t(ru=…, uz=…)`."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t

# Single source for the «flew» column label (reused by the Воронка funnel header
# map in summary_tables, so the RU key + UZ never drift apart).
FLEW_RU: str = "🛫 улетели"
FLEW_UZ: str = "🛫 uchib ketdi"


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
        return _t(ru="Ушло", uz="Ketdi")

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
