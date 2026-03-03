"""Batch list window -- shows contacts from FSM batch with status icons."""

from typing import Any

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, Select
from aiogram_dialog.widgets.text import Const, Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.features.trainee.types import BatchEntry
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.protocols import ManagerRoleReader
from call_bot.services.protocols import BatchFetcher, WebhookResultConsumer


async def batch_list_getter_impl(
    *,
    batch_service: BatchFetcher,
    manager_reader: ManagerRoleReader,
    manager: Manager | None,
    dialog_data: dict[str, Any],
    result_store: WebhookResultConsumer,
    telegram_id: int,
) -> dict[str, object]:
    """Load batch from FSM or fetch first batch from DB."""
    batch: list[BatchEntry] | None = dialog_data.get("batch")

    if batch is None:
        if manager is None:
            return {
                "contacts": [],
                "count": 0,
                "is_empty": True,
                "all_processed": False,
                "batch_empty": ManagerTemplates.batch_empty(),
            }
        managers = await manager_reader.get_active_by_role(ManagerRole.MANAGER)
        managers_sorted = sorted(managers, key=lambda m: m.id)
        if not managers_sorted:
            return {
                "contacts": [],
                "count": 0,
                "is_empty": True,
                "all_processed": False,
                "batch_empty": ManagerTemplates.batch_empty(),
            }
        manager_index = next(
            (i for i, m in enumerate(managers_sorted) if m.id == manager.id),
            0,
        )
        start_id = await batch_service.calc_start_position(
            manager_index=manager_index,
            manager_count=len(managers_sorted),
        )
        try:
            contacts = await batch_service.get_batch(last_contact_id=start_id)
        except BatchExhaustedError:
            return {
                "contacts": [],
                "count": 0,
                "is_empty": True,
                "all_processed": False,
                "batch_empty": ManagerTemplates.batch_empty(),
            }
        batch = [BatchEntry(contact_id=c.id, call_state=None) for c in contacts]
        dialog_data["batch"] = batch
        dialog_data["last_contact_id"] = contacts[-1].id
        dialog_data["sip_line"] = manager.sip_line

    # Merge pending webhook results
    results = await result_store.consume_results(telegram_id)
    for entry in batch:
        cid = entry["contact_id"]
        if cid in results:
            entry["call_state"] = results[cid].call_state
            entry["seconds_talk"] = results[cid].seconds_talk

    items = [
        {
            "id": entry["contact_id"],
            "display": f"{ManagerTemplates.status_icon(entry['call_state'])} {i}",
        }
        for i, entry in enumerate(batch, 1)
    ]
    all_processed = all(e["call_state"] is not None for e in batch)
    return {
        "contacts": items,
        "count": len(items),
        "is_empty": False,
        "all_processed": all_processed,
        "batch_header": ManagerTemplates.batch_header(count=len(items)),
    }


@inject
async def batch_list_getter(
    batch_service: FromDishka[BatchFetcher],
    manager_reader: FromDishka[ManagerRoleReader],
    result_store: FromDishka[WebhookResultConsumer],
    dialog_manager: DialogManager,
    **_kwargs: object,
) -> dict[str, object]:
    """DI-wired getter for aiogram-dialog Window."""
    manager: Manager | None = dialog_manager.middleware_data.get("trainee")
    return await batch_list_getter_impl(
        batch_service=batch_service,
        manager_reader=manager_reader,
        manager=manager,
        dialog_data=dialog_manager.dialog_data,
        result_store=result_store,
        telegram_id=dialog_manager.event.from_user.id,  # type: ignore[union-attr]
    )


async def on_contact_selected(
    _callback: CallbackQuery,
    _widget: Select[dict[str, object]],
    dialog_manager: DialogManager,
    item_id: str,
) -> None:
    """Store selected contact_id and switch to contact card."""
    dialog_manager.dialog_data["contact_id"] = int(item_id)
    await dialog_manager.switch_to(ManagerSG.contact_card)


async def on_new_batch_impl(
    *,
    batch_service: BatchFetcher,
    dialog_data: dict[str, Any],
) -> None:
    """Fetch next circular batch and update FSM."""
    last_id: int = dialog_data["last_contact_id"]
    contacts = await batch_service.get_batch(last_contact_id=last_id)
    dialog_data["batch"] = [
        BatchEntry(contact_id=c.id, call_state=None) for c in contacts
    ]
    dialog_data["last_contact_id"] = contacts[-1].id


@inject
async def on_new_batch(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    batch_service: FromDishka[BatchFetcher],
) -> None:
    """DI-wired on_click for new batch button."""
    await on_new_batch_impl(
        batch_service=batch_service,
        dialog_data=dialog_manager.dialog_data,
    )


batch_list_select: Select[dict[str, object]] = Select(
    text=Format("{item[display]}"),
    id="contact_select",
    item_id_getter=lambda item: str(item["id"]),
    items="contacts",
    on_click=on_contact_selected,  # type: ignore[arg-type]
)

NEW_BATCH_BUTTON = Button(
    text=Const(ManagerTemplates.btn_new_batch()),
    id="new_batch",
    on_click=on_new_batch,
    when="all_processed",
)
