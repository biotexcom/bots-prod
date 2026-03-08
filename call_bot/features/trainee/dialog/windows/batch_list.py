"""Batch list window -- shows contacts from FSM batch with status icons."""

from operator import attrgetter
from typing import Any

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, Group, Select
from aiogram_dialog.widgets.text import Format
from dishka.integrations.aiogram_dialog import FromDishka, inject
from redis.exceptions import RedisError

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.features.trainee.types import BatchEntry, BatchListData
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.protocols import ManagerRoleReader
from call_bot.services.protocols import BatchFetcher, WebhookResultConsumer

logger = structlog.get_logger(__name__)

_RETRYABLE_STATES = frozenset({"BUSY", "NOANSWER", "FAIL"})


def _is_processed(entry: BatchEntry) -> bool:
    """Contact is processed when no more calls will be made."""
    state = entry.get("unitalk_state")
    if state is None:
        return False
    if state in _RETRYABLE_STATES:
        return entry.get("retry_count", 0) >= 1
    return True  # ANSWER, WRONG_PHONE, unknown states


def _empty_batch() -> BatchListData:
    """Return getter dict for an empty/exhausted batch."""
    return {
        "contacts": [],
        "count": 0,
        "is_empty": True,
        "all_processed": False,
        "new_batch_btn_text": ManagerTemplates.btn_new_batch(),
        "batch_empty": ManagerTemplates.batch_empty(),
    }


async def batch_list_getter_impl(
    *,
    batch_service: BatchFetcher,
    manager_reader: ManagerRoleReader,
    manager: Manager | None,
    dialog_data: dict[str, Any],
    result_store: WebhookResultConsumer,
    telegram_id: int,
) -> BatchListData:
    """Load batch from FSM or fetch first batch from DB."""
    batch: list[BatchEntry] | None = dialog_data.get("batch")

    if batch is None:
        if manager is None:
            return _empty_batch()
        managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
        managers_sorted = sorted(managers, key=attrgetter("id"))
        if not managers_sorted:
            return _empty_batch()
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
            return _empty_batch()
        batch = [BatchEntry(contact_id=c.id, unitalk_state=None) for c in contacts]
        dialog_data["batch"] = batch
        dialog_data["last_contact_id"] = contacts[-1].id
        logger.info(
            "batch_loaded",
            telegram_id=telegram_id,
            batch_size=len(contacts),
            start_id=start_id,
            last_contact_id=contacts[-1].id,
        )

    # Merge pending webhook results
    try:
        results = await result_store.consume_results(telegram_id)
    except (ConnectionError, TimeoutError, RedisError):
        logger.warning("consume_results_failed", telegram_id=telegram_id)
        results = {}
    for entry in batch:
        cid = entry["contact_id"]
        if (r := results.get(cid)) is not None:
            entry["unitalk_state"] = r.unitalk_state
            entry["seconds_talk"] = r.seconds_talk

    items = [
        {
            "id": entry["contact_id"],
            "display": (
                f"{
                    ManagerTemplates.status_icon(
                        entry['unitalk_state'],
                        retry_count=entry.get('retry_count', 0),
                    )
                }"
                f" {i}"
            ),
        }
        for i, entry in enumerate(batch, 1)
    ]
    processed = sum(1 for e in batch if _is_processed(e))
    all_processed = processed == len(batch)
    return {
        "contacts": items,
        "count": len(items),
        "is_empty": False,
        "all_processed": all_processed,
        "new_batch_btn_text": ManagerTemplates.btn_new_batch(),
        "batch_header": ManagerTemplates.batch_header(
            count=len(items), processed=processed
        ),
    }


@inject
async def batch_list_getter(
    batch_service: FromDishka[BatchFetcher],
    manager_reader: FromDishka[ManagerRoleReader],
    result_store: FromDishka[WebhookResultConsumer],
    dialog_manager: DialogManager,
    **_kwargs: object,
) -> BatchListData:
    """DI-wired getter for aiogram-dialog Window."""
    # Restore saved batch from FSM (persisted across /start RESET_STACK)
    # middleware_data["state"] is absent during bg.update() redraw
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if dialog_manager.dialog_data.get("batch") is None and fsm_context is not None:
        fsm_data = await fsm_context.get_data()
        saved_batch = fsm_data.get("saved_batch")
        if saved_batch is not None:
            dialog_manager.dialog_data["batch"] = saved_batch
            dialog_manager.dialog_data["last_contact_id"] = fsm_data.get(
                "saved_last_contact_id"
            )
            await fsm_context.update_data(
                saved_batch=None,
                saved_last_contact_id=None,
            )
            tid = dialog_manager.event.from_user.id  # type: ignore[union-attr]
            logger.info("batch_restored_from_fsm", telegram_id=tid)

    # middleware_data["trainee"] is available on Message events (/start).
    # On CallbackQuery (e.g. "Понятно" from onboarding), middleware doesn't
    # set it — reconstruct Manager from manager_id saved by onboarding getter.
    manager: Manager | None = dialog_manager.middleware_data.get("trainee")
    if manager is None:
        manager_id: int | None = dialog_manager.dialog_data.get("manager_id")
        if manager_id is not None:
            all_managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
            manager = next((m for m in all_managers if m.id == manager_id), None)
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


@inject
async def on_new_batch(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    batch_service: FromDishka[BatchFetcher],
) -> None:
    """Fetch next circular batch and update FSM."""
    last_id: int = dialog_manager.dialog_data["last_contact_id"]
    try:
        contacts = await batch_service.get_batch(last_contact_id=last_id)
    except BatchExhaustedError:
        await callback.answer(
            ManagerTemplates.batch_empty(),
            show_alert=True,
        )
        return
    dialog_manager.dialog_data["batch"] = [
        BatchEntry(contact_id=c.id, unitalk_state=None) for c in contacts
    ]
    dialog_manager.dialog_data["last_contact_id"] = contacts[-1].id
    logger.info(
        "new_batch_loaded",
        batch_size=len(contacts),
        last_contact_id=contacts[-1].id,
    )


_contact_select: Select[dict[str, object]] = Select(
    text=Format("{item[display]}"),
    id="contact_select",
    item_id_getter=lambda item: str(item["id"]),
    items="contacts",
    on_click=on_contact_selected,  # type: ignore[arg-type]
)

batch_list_select = Group(_contact_select, width=3)

NEW_BATCH_BUTTON = Button(
    text=Format("{new_batch_btn_text}"),
    id="new_batch",
    on_click=on_new_batch,
    when="all_processed",
)
