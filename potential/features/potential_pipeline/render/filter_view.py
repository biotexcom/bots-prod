"""Filter menu render — text + 2x5 colored keyboard + reset/back row.

Per `docs/potential/potential-list-ui.md` § "Фильтр". Active category =
`style="success"` (green); count=0 = `style="danger"` (red); reset = red
when no filter active.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Final

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotFilterPick,
)
from potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from potential.models.enums import FilterCategory, PotFilterAction

logger = structlog.get_logger(__name__)


# Module-local pending-task set (per .claude/rules/async.md #1 fire-and-forget).
_pending_renders: set[asyncio.Task[None]] = set()


def build_filter_text() -> str:
    return FilterMenuTemplates.menu_title()


_LABEL_FNS: Final[dict[FilterCategory, Callable[..., str]]] = {
    FilterCategory.TODAY_INBOX: FilterMenuTemplates.label_today_inbox,
    FilterCategory.PERIOD: FilterMenuTemplates.label_period,
    FilterCategory.ANALYSES: FilterMenuTemplates.label_analyses,
    FilterCategory.IDLE: FilterMenuTemplates.label_idle,
    FilterCategory.FINALS: FilterMenuTemplates.label_finals,
}


def _label(cat: FilterCategory, n: int) -> str:
    return _LABEL_FNS[cat](count=n)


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


# Phase S11 spec §3.3 layout:
#   Row 1: 📌 На сегодня (full width — solo)
#   Row 2: 🌙 Месячные | 🧪 Анализы
#   Row 3: 💤 Простаивают | 🔴 Отказы
#   Row 4: 🗑 Сбросить | ◀ Назад
_SOLO: Final[FilterCategory] = FilterCategory.TODAY_INBOX
_PAIRED_ROWS: Final[tuple[tuple[FilterCategory, FilterCategory], ...]] = (
    (FilterCategory.PERIOD, FilterCategory.ANALYSES),
    (FilterCategory.IDLE, FilterCategory.FINALS),
)


def build_filter_keyboard(
    *,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    # Solo row.
    rows.append(
        [
            styled_button(
                text=_label(_SOLO, counts.get(_SOLO, 0)),
                callback_data=PotFilterPick(category=_SOLO).pack(),
                style=_style_for(_SOLO, active=active, n=counts.get(_SOLO, 0)),
            ),
        ]
    )
    for left, right in _PAIRED_ROWS:
        rows.append(
            [
                styled_button(
                    text=_label(left, counts.get(left, 0)),
                    callback_data=PotFilterPick(category=left).pack(),
                    style=_style_for(left, active=active, n=counts.get(left, 0)),
                ),
                styled_button(
                    text=_label(right, counts.get(right, 0)),
                    callback_data=PotFilterPick(category=right).pack(),
                    style=_style_for(right, active=active, n=counts.get(right, 0)),
                ),
            ]
        )
    # Reset / Back row.
    reset_style: ButtonStyle = "danger" if active is None else "primary"
    rows.append(
        [
            styled_button(
                text=FilterMenuTemplates.btn_reset(),
                callback_data=PotFilterMeta(action=PotFilterAction.RESET).pack(),
                style=reset_style,
            ),
            styled_button(
                text=FilterMenuTemplates.btn_back(),
                callback_data=PotFilterMeta(action=PotFilterAction.BACK_TO_LIST).pack(),
                style="primary",
            ),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_filter_menu(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
) -> None:
    text = build_filter_text()
    kb = build_filter_keyboard(active=active, counts=counts)
    await edit_message(
        bot,
        chat_id=chat_id,
        message_id=message_id,
        text=text,
        reply_markup=kb,
    )


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_renders.discard(task)
    if task.cancelled():
        return
    if (exc := task.exception()) is not None:
        logger.error("filter_render_failed", exc_info=exc)


def fire_and_forget_filter_render(
    *,
    bot: Bot,
    chat_id: int,
    message_id: int,
    active: FilterCategory | None,
    counts: dict[FilterCategory, int],
) -> None:
    """Per `.claude/rules/async.md` #1: track in module-level set + add_done_callback
    to prevent GC of the Task and surface exceptions to the logger.
    """
    task = asyncio.create_task(
        render_filter_menu(
            bot=bot,
            chat_id=chat_id,
            message_id=message_id,
            active=active,
            counts=counts,
        ),
        name=f"pot-filter-render-{chat_id}-{message_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_filter_renders() -> None:
    if _pending_renders:
        await asyncio.gather(*_pending_renders, return_exceptions=True)
