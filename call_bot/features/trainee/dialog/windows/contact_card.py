"""Contact card window -- call via Unitalk + manual result recording."""

import structlog
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, SwitchTo
from aiogram_dialog.widgets.text import Const
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.features.trainee.types import BatchEntry
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.services.protocols import CallInitiator, WebhookResultConsumer

logger = structlog.get_logger(__name__)


# --- Getter ---


async def contact_card_getter_impl(
    *,
    contact_id: int,
    reader: ContactByIdReader,
    batch: list[BatchEntry],
    result_store: WebhookResultConsumer,
    telegram_id: int,
) -> dict[str, object]:
    """Load contact by id and merge webhook results (pure logic)."""
    contact = await reader.get_by_id(contact_id)

    # Merge pending webhook results
    results = await result_store.consume_results(telegram_id)
    for entry in batch:
        cid = entry["contact_id"]
        if cid in results:
            entry["call_state"] = results[cid].call_state
            entry["seconds_talk"] = results[cid].seconds_talk

    # Find this contact's state
    call_state: str | None = None
    seconds_talk: int = 0
    for entry in batch:
        if entry["contact_id"] == contact_id:
            call_state = entry.get("call_state")
            seconds_talk = entry.get("seconds_talk", 0)
            break

    card_text = ManagerTemplates.contact_card(
        phone=contact.phone,
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=contact.cesarean_count,
        blood_type=contact.blood_type,
    )
    result: dict[str, object] = {
        "contact_id": contact.id,
        "phone": contact.phone,
        "name": contact.name or contact.phone,
        "city": contact.city,
        "age": contact.age,
        "card_text": card_text,
        "has_result": call_state is not None,
        "no_result": call_state is None,
    }
    if call_state is not None:
        result["result_text"] = ManagerTemplates.call_result_text(
            call_state=call_state,
            seconds_talk=seconds_talk,
        )
    return result


@inject
async def contact_card_getter(
    dialog_manager: DialogManager,
    reader: FromDishka[ContactByIdReader],
    result_store: FromDishka[WebhookResultConsumer],
    **_kwargs: object,
) -> dict[str, object]:
    """DI-wired getter for aiogram-dialog Window."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    result = await contact_card_getter_impl(
        contact_id=contact_id,
        reader=reader,
        batch=batch,
        result_store=result_store,
        telegram_id=dialog_manager.event.from_user.id,  # type: ignore[union-attr]
    )
    dialog_manager.dialog_data["phone"] = result["phone"]
    return result


# --- Call handler ---


async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiator: CallInitiator,
) -> str | None:
    """Initiate call via Unitalk API.

    Returns error message string on failure, None on success.
    """
    if sip_line is None:
        return ManagerTemplates.call_error_no_sip()

    try:
        await call_initiator.direct_call(
            sip=sip_line,
            number=phone,
            meta=f"{contact_id}:{telegram_id}",
        )
    except SipNotFoundError:
        return ManagerTemplates.call_error_no_sip()
    except SipNotReadyError:
        return ManagerTemplates.call_error_sip_busy()
    except WrongPhoneError:
        return ManagerTemplates.call_error_wrong_phone()
    except UnitalkError as exc:
        logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
        return ManagerTemplates.call_error_generic()

    return None


@inject
async def on_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
) -> None:
    """DI-wired on_click for call button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    phone: str = dialog_manager.dialog_data["phone"]
    sip_line: str | None = dialog_manager.dialog_data.get("sip_line")

    error = await on_call_impl(
        sip_line=sip_line,
        phone=phone,
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
        call_initiator=call_initiator,
    )
    if error is not None:
        await callback.answer(error, show_alert=True)
    else:
        await callback.answer(ManagerTemplates.call_initiated())


# --- Result handlers (moved from call_result.py) ---


async def on_reached_impl(
    *,
    contact_id: int,
    dialog_manager: DialogManager,
) -> None:
    """Record reached — update call_state in FSM batch."""
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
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
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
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


# --- Widgets ---


CALL_BUTTON = Button(
    text=Const(ManagerTemplates.btn_call()),
    id="call",
    on_click=on_call,
    when="no_result",
)

REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_reached()),
    id="reached",
    on_click=on_reached,
    when="no_result",
)

NOT_REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_not_reached()),
    id="not_reached",
    on_click=on_not_reached,
    when="no_result",
)

BACK_BUTTON = SwitchTo(
    text=Const(ManagerTemplates.btn_back()),
    id="to_batch_list",
    state=ManagerSG.batch_list,
)
