"""Onboarding window — shows instructions on every /start."""

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.models.manager import Manager


async def onboarding_getter(
    dialog_manager: DialogManager,
    **_kwargs: object,
) -> dict[str, object]:
    """Return onboarding instruction text and persist manager info in dialog_data.

    The onboarding getter runs on the /start Message event, where
    middleware_data["trainee"] is available. We save manager_id and sip_line
    to dialog_data so batch_list_getter can access them after the
    CallbackQuery switch (when middleware_data["trainee"] is not set).
    """
    manager: Manager | None = dialog_manager.middleware_data.get("trainee")
    if manager is not None:
        dialog_manager.dialog_data["manager_id"] = manager.id
        dialog_manager.dialog_data["sip_line"] = manager.sip_line

    return {"instruction": ManagerTemplates.help_instruction()}


async def on_understood(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """Switch to batch list after user acknowledges onboarding."""
    await dialog_manager.switch_to(ManagerSG.batch_list)


UNDERSTOOD_BUTTON = Button(
    text=Const(ManagerTemplates.btn_understood()),
    id="understood",
    on_click=on_understood,
)
