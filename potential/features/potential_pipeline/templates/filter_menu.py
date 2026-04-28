"""Bilingual templates for the filter menu (potential-list-ui.md §3 — Phase S11)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class FilterMenuTemplates:
    """Bilingual filter menu strings — every method returns _t(ru, uz)."""

    @staticmethod
    def menu_title() -> str:
        return _t(
            ru="🎯 Фильтр (выбери один)",
            uz="🎯 Filtr (bittasini tanla)",
        )

    @staticmethod
    def label_today_inbox(*, count: int) -> str:
        return _t(ru=f"📌 На сегодня ({count})", uz=f"📌 Bugunga ({count})")

    @staticmethod
    def label_period(*, count: int) -> str:
        return _t(ru=f"🌙 Месячные ({count})", uz=f"🌙 Oylik ({count})")

    @staticmethod
    def label_analyses(*, count: int) -> str:
        return _t(ru=f"🧪 Анализы ({count})", uz=f"🧪 Analizlar ({count})")

    @staticmethod
    def label_idle(*, count: int) -> str:
        return _t(
            ru=f"💤 Простаивают ({count})",
            uz=f"💤 Bo'sh turibdi ({count})",
        )

    @staticmethod
    def label_finals(*, count: int) -> str:
        return _t(ru=f"🔴 Отказы ({count})", uz=f"🔴 Rad etilgan ({count})")

    @staticmethod
    def btn_reset() -> str:
        return _t(ru="🗑 Сбросить", uz="🗑 Tashlab yuborish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def popup_already_active() -> str:
        return _t(
            ru="Этот фильтр уже выбран",
            uz="Bu filtr allaqachon tanlangan",
        )

    @staticmethod
    def popup_nothing_to_reset() -> str:
        return _t(
            ru="Нечего сбрасывать",
            uz="Tashlab yuborish uchun hech narsa yo'q",
        )

    @staticmethod
    def popup_empty_in_category() -> str:
        return _t(
            ru="Нет кандидаток в этой категории",
            uz="Bu kategoriyada nomzod yo'q",
        )

    @staticmethod
    def popup_pipeline_empty() -> str:
        """When the trainee's pipeline is wholly empty (no contacts at all)."""
        return _t(
            ru="Список пуст — пока нет ни одного контакта",
            uz="Ro'yxat bo'sh — hali kontakt yo'q",
        )

    @staticmethod
    def category_label_for_header(category: str) -> str:
        """Bare bilingual label per FilterCategory value (no count) — used by
        ListTemplates.header when a filter is active.
        """
        labels = {
            "today_inbox": _t(ru="📌 На сегодня", uz="📌 Bugunga"),
            "period": _t(ru="🌙 Месячные", uz="🌙 Oylik"),
            "analyses": _t(ru="🧪 Анализы", uz="🧪 Analizlar"),
            "idle": _t(ru="💤 Простаивают", uz="💤 Bo'sh turibdi"),
            "finals": _t(ru="🔴 Отказы", uz="🔴 Rad etilgan"),
        }
        return labels.get(category, category)
