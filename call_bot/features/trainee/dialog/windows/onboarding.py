"""Onboarding window — shows instructions on every /start."""

import structlog
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Format

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import OnboardingTemplates
from call_bot.models.manager import Manager

logger = structlog.get_logger(__name__)


async def onboarding_getter(
    dialog_manager: DialogManager,
    **_kwargs: object,
) -> dict[str, object]:
    """Return onboarding instruction text and persist manager_id in dialog_data.

    The onboarding getter runs on the /start Message event, where
    middleware_data["trainee"] is available. We save manager_id
    to dialog_data so batch_list_getter can access it after the
    CallbackQuery switch (when middleware_data["trainee"] is not set).
    """
    manager: Manager | None = dialog_manager.middleware_data.get("trainee")
    if manager is not None:
        dialog_manager.dialog_data["manager_id"] = manager.id

    logger.info("onboarding_shown")
    return {
        "instruction": OnboardingTemplates.help_instruction(),
        "btn_understood": OnboardingTemplates.btn_understood(),
    }


async def on_understood(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """Switch to batch list after user acknowledges onboarding."""
    logger.info("onboarding_completed")
    await dialog_manager.switch_to(ManagerSG.batch_list)


UNDERSTOOD_BUTTON = Button(
    text=Format("{btn_understood}"),
    id="understood",
    on_click=on_understood,
)
