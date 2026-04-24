"""Bilingual templates for the potential list view.

Pattern: frozen dataclass + @staticmethod. Every user-visible string goes
through libs.i18n._t(ru, uz). Test asserts both branches (architecture §0).
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ListTemplates:
    @staticmethod
    def header(
        *,
        total: int,
        filter_label: str | None = None,
        matched: int | None = None,
    ) -> str:
        """List header. Without filter: '📋 Потенциальные (N)'.
        With filter: '📋 Потенциальные (matched/N • Фильтр: label)'.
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

    # Backwards-compat alias used by S1b `render_empty_list`.
    @staticmethod
    def no_candidates_yet() -> str:
        return ListTemplates.empty_placeholder()

    @staticmethod
    def row(*, index: int, name: str | None, state_lines: list[str]) -> str:
        from html import escape

        display_name = name or _t(ru="без имени", uz="ismsiz")
        # Bold via HTML parse_mode (project default). Escape user-provided
        # name to prevent stray '<', '>', '&' from breaking the HTML parser.
        head = f"{index}. <b>{escape(display_name)}</b>"
        if not state_lines:
            return head
        # First state on same row as name, rest indented.
        first, rest = state_lines[0], state_lines[1:]
        indent = "       "
        body = f" — {first}"
        if rest:
            body += "\n" + "\n".join(f"{indent}{s}" for s in rest)
        return head + body

    # --- Button labels (locale-independent icons) ---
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
    def popup_page_counter(*, page: int, total_pages: int) -> str:
        return _t(
            ru=f"Страница {page} из {total_pages}",
            uz=f"{total_pages} dan {page}-sahifa",
        )


# Backwards-compat alias for S1b empty-list render.
EmptyListTemplates = ListTemplates
