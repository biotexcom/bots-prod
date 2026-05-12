"""Bilingual templates for the filter menu (Phase S18b — design §4.6)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t
from potential.models.enums import FilterCategory, SubFilterKind

_SUB_ICON: dict[SubFilterKind, str] = {
    SubFilterKind.COKE: "💊",
    SubFilterKind.PERIOD: "🌙",
    SubFilterKind.DOCTOR: "🥼",
    SubFilterKind.TREATMENT: "🤒",
    SubFilterKind.ANALYSES: "🧪",
    SubFilterKind.FLIGHT: "✈️",
    SubFilterKind.DIF: "💉",
}

_ICON: dict[FilterCategory, str] = {
    FilterCategory.NEW: "🆕",
    FilterCategory.TRACK_A: "💊🌙",
    FilterCategory.TRACK_B: "🥼🤒🧪",
    FilterCategory.TRACK_C: "🔖",
    FilterCategory.TRACK_D: "✈️💉",
    FilterCategory.IDLE: "💤",
}


@dataclass(frozen=True, slots=True)
class FilterMenuTemplates:
    @staticmethod
    def icon_label(category: FilterCategory) -> str:
        return _ICON.get(category, "?")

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
    def sub_icon(sub: SubFilterKind) -> str:
        return _SUB_ICON.get(sub, "?")

    @staticmethod
    def popup_sub_already_active() -> str:
        return _t(
            ru="Этот подфильтр уже выбран",
            uz="Bu kichik filtr allaqachon tanlangan",
        )

    @staticmethod
    def popup_empty_in_category() -> str:
        return _t(
            ru="Нет кандидаток в этой категории",
            uz="Bu kategoriyada nomzod yo'q",
        )

    @staticmethod
    def popup_filter_reset() -> str:
        return _t(ru="✅ Фильтр сброшен", uz="✅ Filtr tashlab yuborildi")

    @staticmethod
    def popup_pipeline_empty() -> str:
        return _t(
            ru="Список пуст — нечего фильтровать",
            uz="Ro'yxat bo'sh — filtrlash uchun hech narsa yo'q",
        )

    @staticmethod
    def category_label_for_header(category_value: str) -> str:
        try:
            cat = FilterCategory(category_value)
        except ValueError:
            return category_value
        return _ICON.get(cat, category_value)

    @staticmethod
    def empty_state_for(category: FilterCategory) -> str:
        if category == FilterCategory.NEW:
            return _t(ru="🆕 Новых нет", uz="🆕 Yangilari yo'q")
        if category == FilterCategory.TRACK_A:
            return _t(ru="🌙 Нет активных циклов", uz="🌙 Faol sikllar yo'q")
        if category == FilterCategory.TRACK_B:
            return _t(
                ru="🧪 Нет активных анализов или лечения",
                uz="🧪 Faol tahlillar yoki davolanish yo'q",
            )
        if category == FilterCategory.TRACK_C:
            return _t(ru="🔖 Никто не в «Другое»", uz="🔖 Hech kim «Boshqa» da emas")
        if category == FilterCategory.TRACK_D:
            return _t(
                ru="💉 Нет активных ДИФ или финалов",
                uz="💉 Faol DIF yoki finallar yo'q",
            )
        if category == FilterCategory.IDLE:
            return _t(ru="💤 Никто не простаивает", uz="💤 Hech kim bo'sh turmagan")
        return _t(ru="📋 Список пуст", uz="📋 Ro'yxat bo'sh")
