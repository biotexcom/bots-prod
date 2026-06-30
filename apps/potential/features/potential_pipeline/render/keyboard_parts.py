"""Shared card-selection + pagination row builders (S22c §16)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from aiogram.types import InlineKeyboardButton

from apps.potential.common.constants import PAGE_SIZE
from apps.potential.features.potential_pipeline.callbacks import PotListOpen
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.templates.list import ListTemplates
from apps.potential.models.enums import PriorityGroup
from apps.potential.models.list_page import CandidateRow, ListPageData
from libs.telegram.colored_button import styled_button

# Sentinel page values → popup callables. Matches the sentinels produced by
# build_pagination_row (0 = ⏮ at first, -1 = ◀ at first, -2 = ▶ at last,
# -3 = ⏭ at last). Shared by list / filter / search pagination handlers.
DEAD_END_POPUP: Final[dict[int, Callable[[], str]]] = {
    0: ListTemplates.popup_already_first_page,
    -1: ListTemplates.popup_no_prev_page,
    -2: ListTemplates.popup_no_next_page,
    -3: ListTemplates.popup_already_last_page,
}

_GROUP_ICON: Final[dict[PriorityGroup, str]] = {
    PriorityGroup.NEW: "🆕",
    PriorityGroup.FINAL: ActionIcon.FLIGHT.value,
    PriorityGroup.DIF: ActionIcon.DIF.value,
    PriorityGroup.TREATMENT: ActionIcon.TREATMENT.value,
    PriorityGroup.DOCTOR_1ST: ActionIcon.DOCTOR_1ST.value,
    PriorityGroup.DOCTOR_2ND: ActionIcon.DOCTOR_2ND.value,
    PriorityGroup.ANALYSES: ActionIcon.ANALYSES.value,
    PriorityGroup.COKE: ActionIcon.COKE.value,
    PriorityGroup.WAITING_PERIOD: ActionIcon.PERIOD.value,
    PriorityGroup.OTHER: ActionIcon.OTHER.value,
    PriorityGroup.IDLE: "💤",
}


def neighbour_icon(row: CandidateRow | None) -> str | None:
    if row is None:
        return None
    return _GROUP_ICON.get(row.priority_group)


def build_card_selection_row(
    data: ListPageData,
) -> list[InlineKeyboardButton]:
    if not data.rows:
        return []
    offset = (data.page - 1) * PAGE_SIZE
    buttons: list[InlineKeyboardButton] = []
    for i, row in enumerate(data.rows):
        display_index = offset + i + 1
        buttons.append(
            styled_button(
                text=str(display_index),
                callback_data=PotListOpen(contact_id=row.id).pack(),
                style="primary",
            )
        )
    return buttons


def build_pagination_row(
    data: ListPageData,
    *,
    page_callback: Callable[[int], str],
) -> list[InlineKeyboardButton]:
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

    return [
        styled_button(
            text=ListTemplates.btn_first(),
            callback_data=page_callback(1 if can_prev else 0),
            style="success" if can_prev else "danger",
        ),
        styled_button(
            text=prev_label,
            callback_data=page_callback(data.page - 1 if can_prev else -1),
            style="success" if can_prev else "danger",
        ),
        InlineKeyboardButton(
            text=ListTemplates.btn_page_counter(
                page=data.page,
                total_pages=total_pages,
            ),
            callback_data=page_callback(data.page),
        ),
        styled_button(
            text=next_label,
            callback_data=page_callback(data.page + 1 if can_next else -2),
            style="success" if can_next else "danger",
        ),
        styled_button(
            text=ListTemplates.btn_last(),
            callback_data=page_callback(total_pages if can_next else -3),
            style="success" if can_next else "danger",
        ),
    ]
