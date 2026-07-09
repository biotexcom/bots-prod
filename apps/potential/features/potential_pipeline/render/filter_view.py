"""Filter menu render — card selection + pagination + category icons + back/reset.

Icon buttons without text. Active = green, count=0 = red.
Two render modes: keyboard-only (open) via edit_keyboard,
text+keyboard (pick/reset) via edit_message. Both fire-and-forget.
"""

from __future__ import annotations

import asyncio
from typing import Final

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotFilterPage,
    PotFilterPick,
    PotSubFilterPick,
)
from apps.potential.features.potential_pipeline.render.keyboard_parts import (
    build_card_selection_row,
    build_pagination_row,
)
from apps.potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from apps.potential.models.enums import FilterCategory, PotFilterAction, SubFilterKind
from apps.potential.models.list_page import ListPageData
from apps.potential.services.track_state.filter_predicates import CATEGORY_SUBS
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_keyboard, edit_message

logger = structlog.get_logger(__name__)

_pending_renders: set[asyncio.Task[None]] = set()

_ROW_0: Final[tuple[FilterCategory, ...]] = (
    FilterCategory.NEW,
    FilterCategory.TRACK_A,
    FilterCategory.TRACK_B,
)
_ROW_1: Final[tuple[FilterCategory, ...]] = (
    FilterCategory.TRACK_C,
    FilterCategory.TRACK_D,
    FilterCategory.IDLE,
)


def _style_for(
    cat: FilterCategory,
    *,
    active: FilterCategory | None,
    n: int,
) -> ButtonStyle:
    if n == 0:
        return "danger"
    if cat == active:
        return "success"
    return "primary"


def build_filter_keyboard(
    *,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
    data: ListPageData | None = None,
    sub_filter: SubFilterKind | None = None,
    sub_counts: dict[SubFilterKind, int] | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if data is not None:
        card_row = build_card_selection_row(data)
        if card_row:
            rows.append(card_row)
            rows.append(
                build_pagination_row(
                    data,
                    page_callback=lambda p: PotFilterPage(page=p).pack(),
                )
            )

    subs = CATEGORY_SUBS.get(active) if active is not None else None
    if subs and sub_counts is not None:
        sub_row: list[InlineKeyboardButton] = []
        for sub_kind in subs:
            n = sub_counts.get(sub_kind, 0)
            if n == 0:
                style: ButtonStyle = "danger"
            elif sub_filter == sub_kind:
                style = "success"
            else:
                style = "primary"
            sub_row.append(
                styled_button(
                    text=FilterMenuTemplates.sub_icon(sub_kind),
                    callback_data=PotSubFilterPick(sub=sub_kind).pack(),
                    style=style,
                )
            )
        rows.append(sub_row)
    else:
        for row_cats in (_ROW_0, _ROW_1):
            row: list[InlineKeyboardButton] = []
            for cat in row_cats:
                row.append(
                    styled_button(
                        text=FilterMenuTemplates.icon_label(cat),
                        callback_data=PotFilterPick(category=cat).pack(),
                        style=_style_for(cat, active=active, n=counts.get(cat, 0)),
                    )
                )
            rows.append(row)

    is_sub_level = subs is not None and sub_counts is not None
    back_action = (
        PotFilterAction.BACK_FROM_SUB if is_sub_level else PotFilterAction.BACK_TO_LIST
    )
    reset_style: ButtonStyle = "danger" if active is None else "primary"
    rows.append(
        [
            styled_button(
                text=FilterMenuTemplates.btn_back(),
                callback_data=PotFilterMeta(action=back_action).pack(),
                style="primary",
            ),
            styled_button(
                text=FilterMenuTemplates.btn_reset(),
                callback_data=PotFilterMeta(action=PotFilterAction.RESET).pack(),
                style=reset_style,
            ),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_filter_keyboard_only(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
    data: ListPageData | None = None,
) -> None:
    kb = build_filter_keyboard(active=active, counts=counts, data=data)
    await edit_keyboard(bot, chat_id=chat_id, message_id=message_id, reply_markup=kb)


async def render_filter_with_list(  # noqa: PLR0913
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    list_text: str,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
    data: ListPageData | None = None,
    sub_filter: SubFilterKind | None = None,
    sub_counts: dict[SubFilterKind, int] | None = None,
) -> None:
    kb = build_filter_keyboard(
        active=active,
        counts=counts,
        data=data,
        sub_filter=sub_filter,
        sub_counts=sub_counts,
    )
    await edit_message(
        bot, chat_id=chat_id, message_id=message_id, text=list_text, reply_markup=kb
    )


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_renders.discard(task)
    if task.cancelled():
        return
    if (exc := task.exception()) is not None:
        logger.error("filter_render_failed", task_name=task.get_name(), exc_info=exc)


def fire_and_forget_filter_keyboard(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
    data: ListPageData | None = None,
) -> None:
    task = asyncio.create_task(
        render_filter_keyboard_only(
            bot=bot,
            chat_id=chat_id,
            message_id=message_id,
            active=active,
            counts=counts,
            data=data,
        ),
        name=f"pot-filter-kb-{chat_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)


def fire_and_forget_filter_with_list(  # noqa: PLR0913
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    list_text: str,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
    data: ListPageData | None = None,
    sub_filter: SubFilterKind | None = None,
    sub_counts: dict[SubFilterKind, int] | None = None,
) -> None:
    task = asyncio.create_task(
        render_filter_with_list(
            bot=bot,
            chat_id=chat_id,
            message_id=message_id,
            list_text=list_text,
            active=active,
            counts=counts,
            data=data,
            sub_filter=sub_filter,
            sub_counts=sub_counts,
        ),
        name=f"pot-filter-list-{chat_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_filter_renders() -> None:
    if _pending_renders:
        await asyncio.gather(*_pending_renders, return_exceptions=True)
