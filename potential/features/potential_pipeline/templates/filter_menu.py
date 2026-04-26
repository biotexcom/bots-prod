"""Bilingual templates for the filter menu (potential-list-ui.md §"Фильтр")."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t

# Per main-card.md reason-truncation rule, also applied to filter labels in header.
_FILTER_LABEL_MAX_CHARS = 30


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
    def label_today(*, count: int) -> str:
        return _t(ru=f"📅 Сегодня ({count})", uz=f"📅 Bugun ({count})")

    @staticmethod
    def label_overdue(*, count: int) -> str:
        return _t(
            ru=f"⚠️ С просрочкой ({count})",
            uz=f"⚠️ Muddati o'tgan ({count})",
        )

    @staticmethod
    def label_waiting_period(*, count: int) -> str:
        return _t(
            ru=f"⏳ Ждут месячные ({count})",
            uz=f"⏳ Oylik kutilmoqda ({count})",
        )

    @staticmethod
    def label_coke(*, count: int) -> str:
        return _t(
            ru=f"💊 Пьют коки ({count})",
            uz=f"💊 Koki ichmoqda ({count})",
        )

    @staticmethod
    def label_analyses(*, count: int) -> str:
        return _t(
            ru=f"🧪 На анализах ({count})",
            uz=f"🧪 Analizda ({count})",
        )

    @staticmethod
    def label_other(*, count: int) -> str:
        return _t(ru=f"💭 Другое ({count})", uz=f"💭 Boshqa ({count})")

    @staticmethod
    def label_new(*, count: int) -> str:
        return _t(ru=f"🆕 Новые ({count})", uz=f"🆕 Yangi ({count})")

    @staticmethod
    def label_idle(*, count: int) -> str:
        return _t(
            ru=f"💤 Простаивают ({count})",
            uz=f"💤 Bo'sh turibdi ({count})",
        )

    @staticmethod
    def label_rejected(*, count: int) -> str:
        return _t(
            ru=f"🔴 Не подходит ({count})",
            uz=f"🔴 Mos kelmaydi ({count})",
        )

    @staticmethod
    def label_not_joined(*, count: int) -> str:
        return _t(
            ru=f"🏁❌ Не дошла ({count})",
            uz=f"🏁❌ Yetib bormadi ({count})",
        )

    @staticmethod
    def btn_reset() -> str:
        return _t(ru="🗑 Сбросить", uz="🗑 Tashlab yuborish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_filter_open() -> str:
        return _t(ru="🎯 Фильтр", uz="🎯 Filtr")

    @staticmethod
    def popup_already_active() -> str:
        return _t(
            ru="⚠️ Этот фильтр уже выбран",
            uz="⚠️ Bu filtr allaqachon tanlangan",
        )

    @staticmethod
    def popup_nothing_to_reset() -> str:
        return _t(
            ru="⚠️ Нечего сбрасывать",
            uz="⚠️ Tashlab yuborish uchun hech narsa yo'q",
        )

    @staticmethod
    def popup_empty_in_category() -> str:
        return _t(
            ru="⚠️ Нет кандидаток в этой категории",
            uz="⚠️ Bu kategoriyada nomzod yo'q",
        )

    @staticmethod
    def header(*, total: int) -> str:
        return _t(
            ru=f"📋 Потенциальные ({total})",
            uz=f"📋 Potensial ({total})",
        )

    @staticmethod
    def category_label_for_header(category: str) -> str:
        """Bare bilingual label per FilterCategory value (no count) — used by
        ListTemplates.header when a filter is active.
        """
        labels = {
            "today": _t(ru="📅 Сегодня", uz="📅 Bugun"),
            "overdue": _t(ru="⚠️ С просрочкой", uz="⚠️ Muddati o'tgan"),
            "waiting_period": _t(ru="⏳ Ждут месячные", uz="⏳ Oylik kutilmoqda"),
            "coke": _t(ru="💊 Пьют коки", uz="💊 Koki ichmoqda"),
            "analyses": _t(ru="🧪 На анализах", uz="🧪 Analizda"),
            "other": _t(ru="💭 Другое", uz="💭 Boshqa"),
            "new": _t(ru="🆕 Новые", uz="🆕 Yangi"),
            "idle": _t(ru="💤 Простаивают", uz="💤 Bo'sh turibdi"),
            "rejected": _t(ru="🔴 Не подходит", uz="🔴 Mos kelmaydi"),
            "not_joined": _t(ru="🏁❌ Не дошла", uz="🏁❌ Yetib bormadi"),
        }
        return labels.get(category, category)

    @staticmethod
    def header_with_filter(*, matched: int, total: int, filter_label: str) -> str:
        # Truncate filter_label to keep header under 70 chars (Telegram-safe).
        if len(filter_label) > _FILTER_LABEL_MAX_CHARS:
            filter_label = filter_label[: _FILTER_LABEL_MAX_CHARS - 3] + "..."
        return _t(
            ru=f"📋 Потенциальные ({matched}/{total} • Фильтр: {filter_label})",
            uz=f"📋 Potensial ({matched}/{total} • Filtr: {filter_label})",
        )
