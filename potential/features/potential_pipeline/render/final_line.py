"""Phase S11 — REJECTED / NOT_JOINED list lines with relative date."""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.relative_date import days_word
from potential.models.enums import CardMode
from potential.models.list_page import CandidateRow


def build_final_line(row: CandidateRow, today: date) -> str:
    if row.final is None:
        if row.card_mode == CardMode.REJECTED:
            return _t(ru="🔴 Не подходит", uz="🔴 Mos emas")
        return _t(ru="🏁❌ Не попала в программу", uz="🏁❌ Dasturga tushmagan")

    n = max(0, (today - row.final.at).days)
    icon = "🔴" if row.card_mode == CardMode.REJECTED else "🏁❌"
    if n == 0:
        return _t(ru=f"{icon} сегодня", uz=f"{icon} bugun")
    return _t(
        ru=f"{icon} {n} {days_word(n)} назад",
        uz=f"{icon} {n} {days_word(n)} oldin",
    )
