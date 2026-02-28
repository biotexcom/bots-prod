"""Batch list window -- shows up to 10 contacts for the manager."""

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Select
from aiogram_dialog.widgets.text import Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
from call_bot.services.batch_service import BatchService
from call_bot.states.manager import ManagerSG


async def batch_list_getter_impl(
    *,
    batch_service: BatchService,
) -> dict[str, object]:
    """Load batch of contacts for the list window (pure logic)."""
    try:
        contacts = await batch_service.get_batch()
    except BatchExhaustedError:
        return {
            "contacts": [],
            "count": 0,
            "is_empty": True,
            "batch_empty": ManagerDialogTemplates.batch_empty(),
        }
    items = [{"id": c.id, "display": c.name if c.name else c.phone} for c in contacts]
    return {
        "contacts": items,
        "count": len(items),
        "is_empty": False,
        "batch_header": ManagerDialogTemplates.batch_header(count=len(items)),
    }


@inject
async def batch_list_getter(
    batch_service: FromDishka[BatchService],
    **_kwargs: object,
) -> dict[str, object]:
    """DI-wired getter for aiogram-dialog Window."""
    return await batch_list_getter_impl(batch_service=batch_service)


async def on_contact_selected(
    _callback: CallbackQuery,
    _widget: Select[dict[str, object]],
    dialog_manager: DialogManager,
    item_id: str,
) -> None:
    """Store selected contact_id and switch to contact card."""
    dialog_manager.dialog_data["contact_id"] = int(item_id)
    await dialog_manager.switch_to(ManagerSG.contact_card)


batch_list_select: Select[dict[str, object]] = Select(
    text=Format("{item[display]}"),
    id="contact_select",
    item_id_getter=lambda item: str(item["id"]),
    items="contacts",
    on_click=on_contact_selected,  # type: ignore[arg-type]
)
