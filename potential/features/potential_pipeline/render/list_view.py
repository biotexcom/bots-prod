"""List view -- text + keyboard + fire-and-forget render wrapper."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.edit_message import edit_message
from potential.common.constants import PAGE_SIZE
from potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotListOpen,
    PotListPage,
)
from potential.features.potential_pipeline.render.formatting import (
    format_candidate_state_lines,
)
from potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from potential.features.potential_pipeline.templates.list import ListTemplates
from potential.models.enums import PotFilterAction
from potential.models.list_page import ListPageData

logger = structlog.get_logger(__name__)


def build_list_text(data: ListPageData) -> str:
    if data.filter is not None:
        label = FilterMenuTemplates.category_label_for_header(data.filter.value)
        # When filter is active, total_unfiltered is populated by the service.
        # Defensive fallback to 0 if a future caller forgets — better than crash.
        unfiltered = data.total_unfiltered or 0
        header = ListTemplates.header(
            total=unfiltered,
            filter_label=label,
            matched=data.total,
        )
    else:
        header = ListTemplates.header(total=data.total)

    if not data.rows:
        # If a filter narrowed the set to zero, show the header + empty hint.
        if data.filter is not None:
            return header
        return ListTemplates.empty_placeholder()

    lines: list[str] = []
    offset = (data.page - 1) * PAGE_SIZE
    for i, row in enumerate(data.rows, start=offset + 1):
        state_lines = format_candidate_state_lines(row)
        lines.append(
            ListTemplates.row(index=i, name=row.name, state_lines=state_lines),
        )
    return header + "\n\n" + "\n\n".join(lines)


def build_list_keyboard(data: ListPageData) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    # Numbered buttons (up to 2 rows of 5).
    if data.rows:
        offset = (data.page - 1) * PAGE_SIZE
        first5: list[InlineKeyboardButton] = []
        second5: list[InlineKeyboardButton] = []
        for i, row in enumerate(data.rows):
            display_index = offset + i + 1
            button = InlineKeyboardButton(
                text=str(display_index),
                callback_data=PotListOpen(contact_id=row.id).pack(),
            )
            (first5 if i < 5 else second5).append(button)
        if first5:
            rows.append(first5)
        if second5:
            rows.append(second5)
    # Pagination row (always 5 buttons; clamps at ends).
    if data.total_pages > 1 or data.rows:
        total_pages = max(1, data.total_pages)
        rows.append(
            [
                InlineKeyboardButton(
                    text=ListTemplates.btn_first(),
                    callback_data=PotListPage(page=1).pack(),
                ),
                InlineKeyboardButton(
                    text=ListTemplates.btn_prev(),
                    callback_data=PotListPage(page=max(1, data.page - 1)).pack(),
                ),
                InlineKeyboardButton(
                    text=ListTemplates.btn_page_counter(
                        page=data.page,
                        total_pages=total_pages,
                    ),
                    callback_data=PotListPage(page=data.page).pack(),
                ),
                InlineKeyboardButton(
                    text=ListTemplates.btn_next(),
                    callback_data=PotListPage(
                        page=min(total_pages, data.page + 1),
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text=ListTemplates.btn_last(),
                    callback_data=PotListPage(page=total_pages).pack(),
                ),
            ]
        )
    # Filter button — opens the menu. Disjoint `flm:open` prefix → caught
    # by the filter-menu sibling router (NOT card_router).
    rows.append(
        [
            InlineKeyboardButton(
                text=ListTemplates.btn_filter(),
                callback_data=PotFilterMeta(action=PotFilterAction.OPEN).pack(),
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
    # parse_mode defaults to "HTML" in edit_message — required for the
    # <b>name</b> markup in ListTemplates.row.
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
