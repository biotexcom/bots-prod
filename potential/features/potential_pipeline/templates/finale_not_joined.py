"""Bilingual templates for the [🏁❌ Не попала в программу] flow (Phase S6.7).

Mirrors the shape of `period_templates.py::PeriodCancelTemplates` /
`analysis_templates.py::VerdictRejectedTemplates`: a frozen dataclass with
`@staticmethod` methods, every UI string routed through `libs.i18n._t(ru, uz)`.

Bilingual UI rule (templates.md §11): every trainee-facing string MUST go
through `_t(ru, uz)`. Hardcoded Russian only allowed for persisted values
(event_type strings, reason_code) — those live in `services/finale_service.py`
and `models/enums.py`, NOT here.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class FinaleNotJoinedTemplates:
    """Texts for the not-joined flow (4 stages: prompt -> confirm/manual)."""

    @staticmethod
    def prompt() -> str:
        return _t(
            ru="🏁❌ Не попала в программу.\n\nНапиши причину",
            uz="🏁❌ Dasturga tushmadi.\n\nSababini yozing",
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "🏁❌ Не попала в программу\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "🏁❌ Dasturga tushmadi\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "🏁❌ Не попала в программу\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "🏁❌ Dasturga tushmadi\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="🏁❌ Не попала в программу\n\nНапиши своими словами как правильно",
            uz="🏁❌ Dasturga tushmadi\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def btn_save() -> str:
        return _t(ru="✅ Сохранить", uz="✅ Saqlash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'irlash")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


__all__ = ["FinaleNotJoinedTemplates"]
