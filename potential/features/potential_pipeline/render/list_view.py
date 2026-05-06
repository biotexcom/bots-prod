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
from typing import Final

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.time import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message
from potential.common.constants import PAGE_SIZE
from potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotListOpen,
    PotListPage,
    PotRefresh,
    PotSearchMeta,
)
from potential.features.potential_pipeline.render.formatting import (
    format_candidate_state_lines,
)
from potential.features.potential_pipeline.render.name_format import format_list_name
from potential.features.potential_pipeline.render.weekday import header_date_phrase
from potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from potential.features.potential_pipeline.templates.list import ListTemplates
from potential.models.enums import PotFilterAction, PotSearchAction, PriorityGroup
from potential.models.list_page import CandidateRow, ListPageData

logger = structlog.get_logger(__name__)


_GROUP_ICON: Final[dict[PriorityGroup, str]] = {
    PriorityGroup.FINAL: "🎉",
    PriorityGroup.DIF: "💉",
    PriorityGroup.NEW: "🆕",
    PriorityGroup.WAITING_DONOR_VERDICT: "🥼🥼",
    PriorityGroup.ANALYSES: "🧪",
    PriorityGroup.TREATMENT: "🤒",
    PriorityGroup.WAITING_PERIOD: "🌙",
    PriorityGroup.COKE: "💊",
    PriorityGroup.OTHER: "🔖",
    PriorityGroup.IDLE: "💤",
}


def neighbour_icon(row: CandidateRow | None) -> str | None:
    if row is None:
        return None
    return _GROUP_ICON.get(row.priority_group)


def build_list_text(data: ListPageData, *, today: date | None = None) -> str:
    if today is None:
        today = business_today()

    if data.filter is not None:
        label = FilterMenuTemplates.category_label_for_header(data.filter.value)
        unfiltered = (
            data.total_unfiltered if data.total_unfiltered is not None else data.total
        )
        header = ListTemplates.header_with_filter(
            header_date=header_date_phrase(today),
            filter_label=label,
            matched=data.total,
            total_unfiltered=unfiltered,
        )
    else:
        unfiltered = (
            data.total_unfiltered if data.total_unfiltered is not None else data.total
        )
        header = ListTemplates.header_today(
            header_date=header_date_phrase(today),
            total=unfiltered,
        )

    if not data.rows:
        # Empty-state body. PM-S11-11: distinguish "pipeline empty" from
        # "filter narrowed to zero".
        if data.filter is not None:
            body = ListTemplates.empty_state_for(data.filter)
        elif data.total_unfiltered == 0 or data.total == 0:
            body = ListTemplates.empty_placeholder()
        else:
            body = ListTemplates.empty_placeholder()
        return f"{header}\n\n{body}"

    lines: list[str] = []
    offset = (data.page - 1) * PAGE_SIZE
    for i, row in enumerate(data.rows, start=offset + 1):
        state_lines = format_candidate_state_lines(row, today=today)
        display_name = format_list_name(row.name)
        lines.append(
            ListTemplates.row(index=i, name=display_name, state_lines=state_lines),
        )
    return header + "\n\n" + "\n\n".join(lines)


def build_list_keyboard(data: ListPageData) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if data.rows:
        offset = (data.page - 1) * PAGE_SIZE
        number_buttons: list[InlineKeyboardButton] = []
        for i, row in enumerate(data.rows):
            display_index = offset + i + 1
            btn = styled_button(
                text=str(display_index),
                callback_data=PotListOpen(contact_id=row.id).pack(),
                style="primary",
            )
            number_buttons.append(btn)
        if number_buttons:
            rows.append(number_buttons)

    # Pagination row. Sentinels per spec §2.2 / PM-S11-3:
    #   page=0  → [⏮] dead-end ("Вы на первой странице")
    #   page=-1 → [◀] dead-end ("Назад нет")
    #   page=-2 → [▶] dead-end ("Дальше нет")
    #   page=-3 → [⏭] dead-end ("Вы на последней странице")
    if data.total_pages > 1 or data.rows:
        total_pages = max(1, data.total_pages)
        can_prev = data.page > 1
        can_next = data.page < total_pages

        prev_icon = neighbour_icon(data.prev_neighbour_row)
        next_icon = neighbour_icon(data.next_neighbour_row)
        prev_label = (
            f"{prev_icon} {ListTemplates.btn_prev()}".strip()
            if prev_icon
            else ListTemplates.btn_prev()
        )
        next_label = (
            f"{next_icon} {ListTemplates.btn_next()}".strip()
            if next_icon
            else ListTemplates.btn_next()
        )

        rows.append(
            [
                styled_button(
                    text=ListTemplates.btn_first(),
                    callback_data=PotListPage(page=1 if can_prev else 0).pack(),
                    style="success" if can_prev else "danger",
                ),
                styled_button(
                    text=prev_label,
                    callback_data=PotListPage(
                        page=data.page - 1 if can_prev else -1,
                    ).pack(),
                    style="success" if can_prev else "danger",
                ),
                InlineKeyboardButton(
                    text=ListTemplates.btn_page_counter(
                        page=data.page,
                        total_pages=total_pages,
                    ),
                    callback_data=PotListPage(page=data.page).pack(),
                ),
                styled_button(
                    text=next_label,
                    callback_data=PotListPage(
                        page=data.page + 1 if can_next else -2,
                    ).pack(),
                    style="success" if can_next else "danger",
                ),
                styled_button(
                    text=ListTemplates.btn_last(),
                    callback_data=PotListPage(
                        page=total_pages if can_next else -3,
                    ).pack(),
                    style="success" if can_next else "danger",
                ),
            ]
        )

    # Filter + refresh row.
    filter_label: str
    filter_style: ButtonStyle
    if data.filter is None:
        filter_label = ListTemplates.btn_filter()
        filter_style = "primary"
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
        search_style: ButtonStyle = "success"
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
