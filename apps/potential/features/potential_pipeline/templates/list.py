"""Bilingual templates for the potential list view (Phase S11).

Pattern: frozen dataclass + @staticmethod. Every user-visible string goes
through libs.core.i18n._t(ru, uz). Test asserts both branches (architecture §0).

S11 changes (spec §1):
- Header replaces «📋 Потенциальные (N)» with weekday + relative count
  («🗓 пн, 27 апреля · N в работе»).
- Multi-state rows use «↳ » continuation marker (spec §1.5) instead of
  7-space indent.
- Empty-state texts become category-aware (spec §4).
- Pagination dead-end popups (spec §2.2 / PM-S11-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from apps.potential.models.enums import FilterCategory
from libs.core.i18n import _t
from libs.telegram.markdown_html import md_to_telegram_html

if TYPE_CHECKING:
    from apps.potential.features.potential_pipeline.render.formatting import (
        CandidateListView,
    )

_SEPARATOR: Final[str] = "┈" * 12


@dataclass(frozen=True, slots=True)
class ListTemplates:
    @staticmethod
    def header(
        *,
        total: int,
        filter_label: str | None = None,
        matched: int | None = None,
    ) -> str:
        """Phase S11 header. Without filter: '📋 Потенциальные (N)' (legacy).
        With filter: '📋 Потенциальные (matched/N • Фильтр: label)'.

        Phase S11 prefers `header_today` / `header_with_filter` (richer
        text via weekday). This is kept as a defensive default for callers
        that don't have a `today` value.
        """
        if filter_label is None:
            return _t(
                ru=f"📋 Потенциальные ({total})",
                uz=f"📋 Potensial ({total})",
            )
        matched_display = matched if matched is not None else 0
        return _t(
            ru=(
                f"📋 Потенциальные ({matched_display}/{total} • Фильтр: {filter_label})"
            ),
            uz=(f"📋 Potensial ({matched_display}/{total} • Filtr: {filter_label})"),
        )

    @staticmethod
    def header_today(*, header_date: str, shown: int, total: int) -> str:
        return f"<b>{header_date}</b>  <b>{shown}/{total}</b>\n{_SEPARATOR}"

    @staticmethod
    def header_with_filter(
        *,
        header_date: str,
        shown: int,
        total: int,
    ) -> str:
        return f"<b>{header_date}</b>  <b>{shown}/{total}</b>\n{_SEPARATOR}"

    @staticmethod
    def empty_placeholder() -> str:
        return _t(
            ru=(
                "📋 Потенциальные\n\n"
                "Пока нет кандидаток.\n"
                "Закончи обзвон — они появятся здесь."
            ),
            uz=(
                "📋 Potensial\n\n"
                "Hozircha nomzodlar yo'q.\n"
                "Qo'ng'iroqlarni tugating — ular shu yerda paydo bo'ladi."
            ),
        )

    @staticmethod
    def no_candidates_yet() -> str:
        return ListTemplates.empty_placeholder()

    @staticmethod
    def empty_state_for(category: FilterCategory) -> str:
        from apps.potential.features.potential_pipeline.templates.filter_menu import (
            FilterMenuTemplates,
        )

        return FilterMenuTemplates.empty_state_for(category)

    @staticmethod
    def empty_search_results() -> str:
        return _t(
            ru="<b>«Ничего не найдено»</b>",
            uz="<b>«Hech narsa topilmadi»</b>",
        )

    @staticmethod
    def row(  # noqa: C901
        *,
        index: int,
        name: str | None,
        view: CandidateListView | None = None,
        state_lines: list[str] | None = None,
        is_new: bool = False,
        program_icon: str = "",
    ) -> str:
        import html as _html

        from libs.core.i18n import _lang_var

        display_name = name or _t(ru="без имени", uz="ismsiz")
        escaped = _html.escape(display_name)
        if is_new:
            # B8: a re-entered 🆕 girl shows no program icon (it returns once 🆕
            # disappears) — program_icon is ignored by construction.
            return f"{index}. <b>{escaped}</b> 🆕"

        def _head(*, warn: str) -> str:
            # B8: ⚠️ first, the program icon glued to it, ONE space before name.
            badge = f"{warn}{program_icon}"
            return (
                f"{index}. {badge} <b>{escaped}</b>"
                if badge
                else f"{index}. <b>{escaped}</b>"
            )

        if view is not None:
            head = _head(warn="⚠️" if view.is_overdue else "")
            parts = [f"   ↳ {view.main_line}"]
            for exp in view.expandables:
                lang = _lang_var.get()
                raw = exp.full_uz if lang == "uz" else exp.full_ru
                if not raw:
                    raw = exp.full_ru if lang == "uz" else exp.full_uz
                if raw:
                    icon_prefix = f"{exp.icon} " if exp.icon else ""
                    converted = md_to_telegram_html(raw)
                    parts.append(
                        f"<blockquote expandable>{icon_prefix}{converted}</blockquote>"
                    )
            return head + "\n" + "\n".join(parts)
        if state_lines is not None:
            head = _head(warn="")
            if not state_lines:
                return head
            formatted = []
            for s in state_lines:
                if s.startswith("<blockquote"):
                    formatted.append(s)
                elif s.startswith("<b>«"):
                    formatted.append(f"      {s}")
                else:
                    formatted.append(f"   ↳ {s}")
            return head + "\n" + "\n".join(formatted)
        return _head(warn="")

    @staticmethod
    def btn_first() -> str:
        return "⏮"

    @staticmethod
    def btn_prev() -> str:
        return "◀"

    @staticmethod
    def btn_next() -> str:
        return "▶"

    @staticmethod
    def btn_last() -> str:
        return "⏭"

    @staticmethod
    def btn_page_counter(*, page: int, total_pages: int) -> str:
        return f"{page}/{total_pages}"

    @staticmethod
    def btn_filter() -> str:
        return _t(ru="🎯 Фильтр", uz="🎯 Filtr")

    @staticmethod
    def btn_refresh() -> str:
        return _t(ru="🔄 Обновить", uz="🔄 Yangilash")

    @staticmethod
    def popup_already_first_page() -> str:
        return _t(ru="Вы на первой странице", uz="Birinchi sahifadasiz")

    @staticmethod
    def popup_already_last_page() -> str:
        return _t(ru="Вы на последней странице", uz="Oxirgi sahifadasiz")

    @staticmethod
    def popup_no_next_page() -> str:
        return _t(ru="Это последняя страница", uz="Bu oxirgi sahifa")

    @staticmethod
    def popup_no_prev_page() -> str:
        return _t(ru="Это первая страница", uz="Bu birinchi sahifa")

    @staticmethod
    def popup_refreshed(*, time_str: str) -> str:
        return _t(
            ru=f"✅ Обновлено {time_str}",
            uz=f"✅ Yangilandi {time_str}",
        )

    @staticmethod
    def btn_search() -> str:
        return _t(ru="🔍 Поиск", uz="🔍 Qidiruv")

    @staticmethod
    def btn_search_active(*, query: str) -> str:
        return _t(ru=f"🔍 «{query}»", uz=f"🔍 «{query}»")

    @staticmethod
    def popup_search_reset() -> str:
        return _t(ru="✅ Поиск сброшен", uz="✅ Qidiruv tashlab yuborildi")

    @staticmethod
    def popup_search_too_long() -> str:
        return _t(
            ru="⚠️ Поиск максимум 20 символов",
            uz="⚠️ Qidiruv maksimum 20 belgi",
        )

    @staticmethod
    def popup_search_nothing_to_reset() -> str:
        return _t(
            ru="Нечего сбрасывать",
            uz="Tashlab yuborish uchun hech narsa yo'q",
        )

    @staticmethod
    def btn_back_from_submenu() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_search_reset() -> str:
        return _t(ru="🗑 Сбросить", uz="🗑 Tashlab yuborish")


# Backwards-compat alias for S1b empty-list render.
EmptyListTemplates = ListTemplates
