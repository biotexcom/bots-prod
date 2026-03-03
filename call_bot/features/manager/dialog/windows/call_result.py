"""Call result window -- reached / not reached buttons write to FSM batch."""

from typing import Any

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const

from call_bot.features.manager.states import ManagerSG
from call_bot.features.manager.templates import ManagerTemplates


async def on_reached_impl(
    *,
    contact_id: int,
    dialog_manager: DialogManager,
) -> None:
    """Record reached — update call_state in FSM batch."""
    batch: list[dict[str, Any]] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_state"] = "reached"
            break
    await dialog_manager.switch_to(ManagerSG.batch_list)


async def on_not_reached_impl(
    *,
    contact_id: int,
    dialog_manager: DialogManager,
) -> None:
    """Record not reached — update call_state in FSM batch."""
    batch: list[dict[str, Any]] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_state"] = "not_reached"
            break
    await dialog_manager.switch_to(ManagerSG.batch_list)


async def on_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """on_click for reached button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await on_reached_impl(contact_id=contact_id, dialog_manager=dialog_manager)


async def on_not_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """on_click for not reached button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await on_not_reached_impl(contact_id=contact_id, dialog_manager=dialog_manager)


REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_reached()),
    id="reached",
    on_click=on_reached,
)

NOT_REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_not_reached()),
    id="not_reached",
    on_click=on_not_reached,
)

RESULT_HEADER = Const(ManagerTemplates.result_header())
