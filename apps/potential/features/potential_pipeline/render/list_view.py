"""List view -- text + keyboard + fire-and-forget render wrapper (Phase S11).

S11 changes (spec §6 + PM-S11-3):
- Pagination buttons gain neighbour-icon hints (◀ shows last card's icon
  of prev page, ▶ shows first card's icon of next page).
- Dead-end pagination buttons turn red and use sentinel callback values
  (page=0/-1/-2/-3) so dedicated popup handlers can fire.
- New row: filter button (green when active, blue otherwise) + 🔄
  refresh button.
- Header switches to weekday-aware text when a `today` is provided.
"""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.potential.common.constants import PAGE_SIZE
from apps.potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotListPage,
    PotRefresh,
    PotSearchMeta,
)
from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
    plan_hint_for_row,
)
from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.idle_line import build_idle_line
from apps.potential.features.potential_pipeline.render.keyboard_parts import (
    build_card_selection_row,
    build_pagination_row,
)
from apps.potential.features.potential_pipeline.render.name_format import (
    format_list_name,
)
from apps.potential.features.potential_pipeline.render.question_line import (
    build_question_line,
)
from apps.potential.features.potential_pipeline.render.weekday import header_date_phrase
from apps.potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from apps.potential.features.potential_pipeline.templates.list import ListTemplates
from apps.potential.models.enums import (
    PotFilterAction,
    PotSearchAction,
    PriorityGroup,
    ProgramType,
)
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.services.track_state.question_state import QuestionStateKind
from libs.core.timezone import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

# B8: program-icon prefix on list rows — same EFFECTIVE program as the card
# 🎯 line (which renders text labels); the icons match the program-choice
# buttons.
_PROGRAM_ICONS: dict[str, str] = {
    ProgramType.SURROGATE: "🤰",
    ProgramType.SURROGATE_DONOR: "👑",
    ProgramType.DONOR: "👶",
}


def _append_idle_plan_hint(state_lines: list[str], row: CandidateRow) -> None:
    """ф6 §4.3-E: append the remaining-plan hint blockquote to an idle row's
    state lines (no-op when nothing remains)."""
    hint_ru, hint_uz = plan_hint_for_row(row)
    block = format_full_text_block(full_ru=hint_ru, full_uz=hint_uz)
    if block:
        state_lines.append(block)


def _append_question_line(
    state_lines: list[str], row: CandidateRow, today: date
) -> None:
    """f9 §4.10 / clarify 11: an OPEN doctor question shows on the list row with
    its expandable (a CLOSED ruling reaches the list through the 💤 winner)."""
    if row.question.kind is not QuestionStateKind.OPEN:
        return
    line = build_question_line(row.question, today)
    if line is None:
        return
    state_lines.append(line.text)
    block = format_full_text_block(full_ru=line.full_ru, full_uz=line.full_uz)
    if block:
        state_lines.append(block)


def _with_unseen_badge(display_name: str, unseen: int) -> str:
    """1d §D-4.8: ` 💬N` (or bare ` 💬` for one) after the girl's name."""
    if unseen <= 0:
        return display_name
    return f"{display_name} 💬{unseen}" if unseen > 1 else f"{display_name} 💬"


def build_list_text(data: ListPageData, *, today: date | None = None) -> str:  # noqa: C901, PLR0912
    if today is None:
        today = business_today()

    shown = data.total
    total = data.total_unfiltered if data.total_unfiltered is not None else data.total

    if data.filter is not None:
        header = ListTemplates.header_with_filter(
            header_date=header_date_phrase(today),
            shown=shown,
            total=total,
        )
    else:
        header = ListTemplates.header_today(
            header_date=header_date_phrase(today),
            shown=shown,
            total=total,
        )

    if not data.rows:
        if data.search_query is not None:
            body = ListTemplates.empty_search_results()
        elif data.filter is not None:
            body = ListTemplates.empty_state_for(data.filter)
        else:
            body = ListTemplates.empty_placeholder()
        return f"{header}\n\n{body}"

    lines: list[str] = []
    offset = (data.page - 1) * PAGE_SIZE
    for i, row in enumerate(data.rows, start=offset + 1):
        display_name = _with_unseen_badge(
            format_list_name(row.name),
            row.unseen_lab_msgs + row.unseen_doctor_msgs,
        )
        group = row.priority_group
        icon = _PROGRAM_ICONS.get(row.effective_program or "", "")
        if group == PriorityGroup.NEW and row.question.kind is not (
            QuestionStateKind.OPEN
        ):
            lines.append(ListTemplates.row(index=i, name=display_name, is_new=True))
        elif group == PriorityGroup.NEW:
            # The 🆕 template ignores state_lines by construction, so a new girl
            # with an open question rides the state-lines arm instead — the
            # question must be visible regardless of priority group.
            sl: list[str] = []
            _append_question_line(sl, row, today)
            lines.append(
                ListTemplates.row(
                    index=i, name=display_name, state_lines=sl, program_icon=icon
                )
            )
        elif group == PriorityGroup.IDLE:
            idle_line, idle_full = build_idle_line(row, today)
            sl = [idle_line]
            if idle_full:
                sl.append(idle_full)
            _append_idle_plan_hint(sl, row)
            _append_question_line(sl, row, today)
            lines.append(
                ListTemplates.row(
                    index=i, name=display_name, state_lines=sl, program_icon=icon
                )
            )
        else:
            view = format_candidate_view(row, today, filter_=data.filter)
            if view is None:
                # No active stage despite a non-NEW/IDLE group (pathological) —
                # render the 💤 idle line, never a bare name.
                idle_line, idle_full = build_idle_line(row, today)
                sl = [idle_line]
                if idle_full:
                    sl.append(idle_full)
                _append_idle_plan_hint(sl, row)
                _append_question_line(sl, row, today)
                lines.append(
                    ListTemplates.row(
                        index=i, name=display_name, state_lines=sl, program_icon=icon
                    )
                )
            elif row.question.kind is QuestionStateKind.OPEN:
                # An open question joins her stage's MAIN line only — the
                # stage view's expandables/badges are deliberately dropped
                # to keep the list row short.
                sl = [view.main_line]
                _append_question_line(sl, row, today)
                lines.append(
                    ListTemplates.row(
                        index=i, name=display_name, state_lines=sl, program_icon=icon
                    )
                )
            else:
                lines.append(
                    ListTemplates.row(
                        index=i, name=display_name, view=view, program_icon=icon
                    )
                )
    return header + "\n\n" + "\n\n".join(lines)


def build_list_keyboard(data: ListPageData) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    card_row = build_card_selection_row(data)
    if card_row:
        rows.append(card_row)

    if data.rows:
        rows.append(
            build_pagination_row(
                data,
                page_callback=lambda p: PotListPage(page=p).pack(),
            )
        )

    # Filter + refresh row.
    filter_label: str
    filter_style: ButtonStyle
    if data.filter is None:
        filter_label = ListTemplates.btn_filter()
        filter_style = "primary"
    elif data.sub_filter is not None:
        sub_icon = FilterMenuTemplates.sub_icon(data.sub_filter)
        filter_label = f"🎯 {sub_icon}"
        filter_style = "success"
    else:
        short_label = FilterMenuTemplates.category_label_for_header(data.filter.value)
        filter_label = f"🎯 {short_label}"
        filter_style = "success"
    rows.append(
        [
            styled_button(
                text=filter_label,
                callback_data=PotFilterMeta(action=PotFilterAction.OPEN).pack(),
                style=filter_style,
            ),
            styled_button(
                text=ListTemplates.btn_refresh(),
                callback_data=PotRefresh().pack(),
                style="primary",
            ),
        ]
    )

    # Search button row.
    if data.search_query:
        search_label = ListTemplates.btn_search_active(query=data.search_query)
        if data.total == 0:
            search_style: ButtonStyle = "danger"
        else:
            search_style = "success"
    else:
        search_label = ListTemplates.btn_search()
        search_style = "primary"
    rows.append(
        [
            styled_button(
                text=search_label,
                callback_data=PotSearchMeta(action=PotSearchAction.OPEN).pack(),
                style=search_style,
            ),
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_list(
    bot: Bot,
    telegram_id: int,
    data: ListPageData,
    *,
    msg_id: int,
) -> None:
    text = build_list_text(data)
    kb = build_list_keyboard(data)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
    )


_pending_list_renders: set[asyncio.Task[None]] = set()


def _on_list_render_done(task: asyncio.Task[None]) -> None:
    _pending_list_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_list_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_list_render(
    bot: Bot,
    telegram_id: int,
    data: ListPageData,
    *,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_list(bot, telegram_id, data, msg_id=msg_id),
        name=f"pot-list-render-{telegram_id}",
    )
    _pending_list_renders.add(task)
    task.add_done_callback(_on_list_render_done)


async def drain_pending_list_renders() -> None:
    if _pending_list_renders:
        await asyncio.gather(*_pending_list_renders, return_exceptions=True)
