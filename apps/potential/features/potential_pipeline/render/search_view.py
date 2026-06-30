"""Search overlay render — card selection + pagination + status + back/reset row."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.potential.features.potential_pipeline.callbacks import (
    PotSearchMeta,
    PotSearchPage,
)
from apps.potential.features.potential_pipeline.render.keyboard_parts import (
    build_card_selection_row,
    build_pagination_row,
)
from apps.potential.features.potential_pipeline.templates.list import ListTemplates
from apps.potential.models.enums import PotSearchAction
from apps.potential.models.list_page import ListPageData
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_keyboard, edit_message

logger = structlog.get_logger(__name__)

_pending_renders: set[asyncio.Task[None]] = set()


def build_search_keyboard(
    *,
    query: str | None,
    data: ListPageData | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if data is not None:
        card_row = build_card_selection_row(data)
        if card_row:
            rows.append(card_row)
            rows.append(
                build_pagination_row(
                    data,
                    page_callback=lambda p: PotSearchPage(page=p).pack(),
                )
            )

    if query:
        status_text = ListTemplates.btn_search_active(query=query)
        status_style: ButtonStyle = "success"
        reset_style: ButtonStyle = "primary"
    else:
        status_text = ListTemplates.btn_search()
        status_style = "default"
        reset_style = "danger"

    rows.append(
        [
            styled_button(
                text=status_text,
                callback_data=PotSearchMeta(action=PotSearchAction.OPEN).pack(),
                style=status_style,
            ),
        ]
    )
    rows.append(
        [
            styled_button(
                text=ListTemplates.btn_back_from_submenu(),
                callback_data=PotSearchMeta(action=PotSearchAction.BACK).pack(),
                style="primary",
            ),
            styled_button(
                text=ListTemplates.btn_search_reset(),
                callback_data=PotSearchMeta(action=PotSearchAction.RESET).pack(),
                style=reset_style,
            ),
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_search_keyboard_only(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    query: str | None,
    data: ListPageData | None = None,
) -> None:
    kb = build_search_keyboard(query=query, data=data)
    await edit_keyboard(bot, chat_id=chat_id, message_id=message_id, reply_markup=kb)


def _on_done(task: asyncio.Task[None]) -> None:
    _pending_renders.discard(task)
    if task.cancelled():
        return
    if (exc := task.exception()) is not None:
        logger.error("search_render_failed", task_name=task.get_name(), exc_info=exc)


def fire_and_forget_search_keyboard(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    query: str | None,
    data: ListPageData | None = None,
) -> None:
    task = asyncio.create_task(
        render_search_keyboard_only(
            bot=bot,
            chat_id=chat_id,
            message_id=message_id,
            query=query,
            data=data,
        ),
        name=f"pot-search-kb-{chat_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_done)


async def render_search_with_list(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    list_text: str,
    query: str | None,
    data: ListPageData | None = None,
) -> None:
    kb = build_search_keyboard(query=query, data=data)
    await edit_message(
        bot,
        chat_id=chat_id,
        message_id=message_id,
        text=list_text,
        reply_markup=kb,
    )


def fire_and_forget_search_with_list(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    list_text: str,
    query: str | None,
    data: ListPageData | None = None,
) -> None:
    task = asyncio.create_task(
        render_search_with_list(
            bot=bot,
            chat_id=chat_id,
            message_id=message_id,
            list_text=list_text,
            query=query,
            data=data,
        ),
        name=f"pot-search-list-{chat_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_search_renders() -> None:
    if _pending_renders:
        await asyncio.gather(*_pending_renders, return_exceptions=True)
