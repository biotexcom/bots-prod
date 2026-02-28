"""Call result window -- reached / not reached buttons."""

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
from call_bot.services.call_result_service import CallResultService
from call_bot.states.manager import ManagerSG


async def on_reached_impl(
    *,
    contact_id: int,
    call_result_service: CallResultService,
    dialog_manager: DialogManager,
) -> None:
    """Record that the contact was reached (pure logic)."""
    await call_result_service.record(
        contact_id=contact_id,
        reached=True,
    )
    await dialog_manager.switch_to(ManagerSG.batch_list)


async def on_not_reached_impl(
    *,
    contact_id: int,
    call_result_service: CallResultService,
    dialog_manager: DialogManager,
) -> None:
    """Record that the contact was not reached (pure logic)."""
    await call_result_service.record(
        contact_id=contact_id,
        reached=False,
    )
    await dialog_manager.switch_to(ManagerSG.batch_list)


@inject
async def on_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_result_service: FromDishka[CallResultService],
) -> None:
    """DI-wired on_click for reached button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await on_reached_impl(
        contact_id=contact_id,
        call_result_service=call_result_service,
        dialog_manager=dialog_manager,
    )


@inject
async def on_not_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_result_service: FromDishka[CallResultService],
) -> None:
    """DI-wired on_click for not reached button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await on_not_reached_impl(
        contact_id=contact_id,
        call_result_service=call_result_service,
        dialog_manager=dialog_manager,
    )


REACHED_BUTTON = Button(
    text=Const(ManagerDialogTemplates.btn_reached()),
    id="reached",
    on_click=on_reached,
)

NOT_REACHED_BUTTON = Button(
    text=Const(ManagerDialogTemplates.btn_not_reached()),
    id="not_reached",
    on_click=on_not_reached,
)

RESULT_HEADER = Const(ManagerDialogTemplates.result_header())
