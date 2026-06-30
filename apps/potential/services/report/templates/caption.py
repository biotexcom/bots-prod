"""Caption for the TYPED report path (§11.2). Lives in potential (the tool's
project) — potential must not import qa. period_phrase is Claude-provided in the
manager's language, else a DD.MM–DD.MM fallback. Dataclass-template style per
templates.md CRITICAL #2/#3."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class ReportCaptionTemplates:
    @staticmethod
    def report_ready_caption(period_phrase: str) -> str:
        # OWNER-PENDING UZ: final wording lands at spec-sync after owner confirms.
        return _t(
            ru=f"📊 Отчёт за {period_phrase} готов! Если нужен другой период или "
            f"есть вопросы по данным — спрашивайте.",
            uz=f"📊 {period_phrase} uchun hisobot tayyor! Boshqa davr kerak bo'lsa "
            f"yoki ma'lumotlar bo'yicha savollar bo'lsa — so'rang.",
        )
