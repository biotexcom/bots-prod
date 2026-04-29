"""Bilingual templates for the potential list view (Phase S11).

Pattern: frozen dataclass + @staticmethod. Every user-visible string goes
through libs.i18n._t(ru, uz). Test asserts both branches (architecture §0).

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

from libs.i18n import _plural_ru, _plural_uz, _t
from potential.models.enums import FilterCategory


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
    def header_today(*, header_date: str, total: int) -> str:
        """Phase S11 — '🗓 пн, 27 апреля · N в работе' / 'N ish jarayonida'."""
        return _t(
            ru=(
                f"{header_date} · {total} "
                f"{_plural_ru(total, 'в работе', 'в работе', 'в работе')}"
            ),
            uz=f"{header_date} · {total} ish jarayonida",
        )

    @staticmethod
    def header_with_filter(
        *,
        header_date: str,
        filter_label: str,
        matched: int,
        total_unfiltered: int,
    ) -> str:
        """Phase S11 — header with active filter. Spec §1.1."""
        return _t(
            ru=(
                f"{header_date} · фильтр: {filter_label} ({matched}/{total_unfiltered})"
            ),
            uz=(
                f"{header_date} · filtr: {filter_label} ({matched}/{total_unfiltered})"
            ),
        )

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
        """Phase S11 spec §4 — bilingual empty-state text per filter."""
        if category == FilterCategory.TODAY_INBOX:
            return _t(
                ru="✨ Все на сегодня разобраны!",
                uz="✨ Bugungi ishlar bajarildi!",
            )
        if category == FilterCategory.PERIOD:
            return _t(
                ru="🌙 Нет активных циклов",
                uz="🌙 Faol sikllar yo'q",
            )
        if category == FilterCategory.ANALYSES:
            return _t(
                ru="🧪 Нет активных анализов или лечения",
                uz="🧪 Faol tahlillar yoki davolanish yo'q",
            )
        if category == FilterCategory.IDLE:
            return _t(
                ru="💤 Никто не простаивает",
                uz="💤 Hech kim bo'sh turmagan",
            )
        if category == FilterCategory.FINALS:
            return _t(
                ru="🔴 Финалов нет",
                uz="🔴 Yakunlar yo'q",
            )
        return _t(ru="📋 Список пуст", uz="📋 Ro'yxat bo'sh")

    @staticmethod
    def row(*, index: int, name: str | None, state_lines: list[str]) -> str:
        """Phase S11 row — `↳ ` continuation marker for second+ state line."""
        from html import escape

        display_name = name or _t(ru="без имени", uz="ismsiz")
        head = f"{index}. <b>{escape(display_name)}</b>"
        if not state_lines:
            return head
        first, rest = state_lines[0], state_lines[1:]
        body = f" — {first}"
        if rest:
            body += "\n" + "\n".join(f"   ↳ {s}" for s in rest)
        return head + body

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
        return _t(
            ru=f"стр. {page}/{total_pages}",
            uz=f"sah. {page}/{total_pages}",
        )

    @staticmethod
    def btn_filter() -> str:
        return _t(ru="🎯 Фильтр", uz="🎯 Filtr")

    @staticmethod
    def btn_filter_active(*, filter_label: str) -> str:
        return _t(ru=f"🎯 {filter_label}", uz=f"🎯 {filter_label}")

    @staticmethod
    def btn_refresh() -> str:
        return "🔄"

    @staticmethod
    def popup_page_counter(*, page: int, total_pages: int) -> str:
        return _t(
            ru=f"Страница {page} из {total_pages}",
            uz=f"{total_pages} dan {page}-sahifa",
        )

    @staticmethod
    def popup_already_first_page() -> str:
        return _t(ru="Вы на первой странице", uz="Birinchi sahifadasiz")

    @staticmethod
    def popup_already_last_page() -> str:
        return _t(ru="Вы на последней странице", uz="Oxirgi sahifadasiz")

    @staticmethod
    def popup_no_next_page() -> str:
        return _t(ru="Дальше нет", uz="Yana yo'q")

    @staticmethod
    def popup_no_prev_page() -> str:
        return _t(ru="Назад нет", uz="Orqaga yo'q")


# Backwards-compat alias for S1b empty-list render.
EmptyListTemplates = ListTemplates


# Pluralization helpers used by header_today / similar — exposed for tests.
def _plural_for(
    n: int, ru_one: str, ru_few: str, ru_many: str, uz_one: str, uz_other: str
) -> str:
    """Tiny helper if a caller needs plural-aware text outside the template."""
    return _t(
        ru=_plural_ru(n, ru_one, ru_few, ru_many), uz=_plural_uz(n, uz_one, uz_other)
    )
