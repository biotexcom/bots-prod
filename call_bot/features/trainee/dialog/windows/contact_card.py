"""Contact card window -- getter + widgets for stateful call flow."""

import structlog
from aiogram.fsm.context import FSMContext
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, SwitchTo
from aiogram_dialog.widgets.text import Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.dialog.windows.contact_card_actions import (
    on_call,
    on_cancel_call,
    on_retry,
)
from call_bot.features.trainee.dialog.windows.helpers import (
    find_batch_entry,
    merge_webhook_results,
)
from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from call_bot.features.trainee.types import BatchEntry, ContactCardData
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.services.protocols import CallPollerEnsurer, WebhookResultConsumer
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)

_RETRYABLE_STATES = frozenset({"BUSY", "NOANSWER", "FAIL"})
_MAX_RETRIES = 1


def _base_card(
    *,
    contact_id: int,
    phone: str,
    name: str,
    card_text: str,
) -> ContactCardData:
    """Build base ContactCardData with default flags."""
    return {
        "contact_id": contact_id,
        "phone": phone,
        "name": name,
        "card_text": card_text,
        "has_result": False,
        "show_call": False,
        "show_retry": False,
        "is_calling": False,
        "show_back": True,
        "show_cancel": False,
        "call_btn_text": "",
        "cancel_btn_text": ContactCardTemplates.btn_reset_waiting(),
        "retry_btn_text": ContactCardTemplates.btn_retry_call(),
        "back_btn_text": ContactCardTemplates.btn_back(),
    }


# --- Getter ---


async def contact_card_getter_impl(
    *,
    contact_id: int,
    reader: ContactByIdReader,
    batch: list[BatchEntry],
    result_store: WebhookResultConsumer,
    telegram_id: int,
    poller_ensurer: CallPollerEnsurer | None = None,
) -> ContactCardData:
    """Load contact by id and determine card state (pure logic).

    Card states (determined by batch entry flags):
    - DONE_REACHED: unitalk_state=ANSWER -> result text, no retry
    - DONE_RETRY: unitalk_state BUSY/NO_ANSWER/CANCEL, retry<2
    - DONE_UNKNOWN: unknown unitalk_state -> result text, no retry
    - CALLING: call_initiated_at set -> no buttons
    - INITIAL: no call_initiated_at, no unitalk_state -> call button
    """
    try:
        contact = await reader.get_by_id(contact_id)
    except ContactNotFoundError:
        base = _base_card(
            contact_id=contact_id,
            phone="",
            name="",
            card_text=ContactCardTemplates.contact_not_found(),
        )
        base["has_result"] = True
        base["result_text"] = ""
        return base

    # Merge pending webhook results
    await merge_webhook_results(batch, result_store, telegram_id)

    # Find this contact's entry
    entry = find_batch_entry(batch, contact_id)
    unitalk_state = entry.get("unitalk_state") if entry else None
    seconds_talk = entry.get("seconds_talk", 0) if entry else 0
    call_initiated_at = entry.get("call_initiated_at") if entry else None
    retry_count = entry.get("retry_count", 0) if entry else 0
    call_error = entry.get("call_error") if entry else None

    card_text = ContactCardTemplates.contact_card(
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

    base = _base_card(
        contact_id=contact.id,
        phone=contact.phone,
        name=contact.name or contact.phone,
        card_text=card_text,
    )

    # DONE states (unitalk_state is set)
    if unitalk_state is not None:
        base["has_result"] = True
        base["result_text"] = ContactCardTemplates.call_result_text(
            unitalk_state=unitalk_state,
            seconds_talk=seconds_talk,
        )
        base["show_retry"] = (
            unitalk_state in _RETRYABLE_STATES and retry_count < _MAX_RETRIES
        )
        return base

    # ERROR state (SIP error written by on_call, no webhook result yet)
    if call_error is not None:
        show_call = call_error != "wrong_phone"
        base["has_result"] = True
        base["result_text"] = ContactCardTemplates.call_error_text(call_error)
        base["show_call"] = show_call
        if show_call:
            base["call_btn_text"] = (
                ContactCardTemplates.btn_retry_call()
                if retry_count > 0
                else ContactCardTemplates.btn_call()
            )
        return base

    # CALLING state (call_initiated_at set, waiting for result)
    if call_initiated_at is not None:
        if poller_ensurer is not None:
            poller_ensurer.ensure_polling(
                contact_id=contact_id,
                phone=contact.phone,
                telegram_id=telegram_id,
                call_initiated_at=call_initiated_at,
                lang=_lang_var.get(),
            )
        base["is_calling"] = True
        base["show_back"] = False
        base["show_cancel"] = True
        base["calling_text"] = ContactCardTemplates.call_in_progress()
        return base

    # INITIAL state -- show call button
    base["show_call"] = True
    base["call_btn_text"] = (
        ContactCardTemplates.btn_retry_call()
        if retry_count > 0
        else ContactCardTemplates.btn_call()
    )
    return base


@inject
async def contact_card_getter(
    dialog_manager: DialogManager,
    reader: FromDishka[ContactByIdReader],
    result_store: FromDishka[WebhookResultConsumer],
    poller_ensurer: FromDishka[CallPollerEnsurer],
    **_kwargs: object,
) -> ContactCardData:
    """DI-wired getter for aiogram-dialog Window."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    result = await contact_card_getter_impl(
        contact_id=contact_id,
        reader=reader,
        batch=batch,
        result_store=result_store,
        telegram_id=dialog_manager.event.from_user.id,  # type: ignore[union-attr]
        poller_ensurer=poller_ensurer,
    )
    dialog_manager.dialog_data["phone"] = result["phone"]

    # Clear call protection when result received (e.g. webhook DONE)
    # middleware_data["state"] is absent during bg.update() redraw
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if result.get("has_result") and fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=None)

    logger.info(
        "contact_card_rendered",
        contact_id=contact_id,
        has_result=result.get("has_result"),
        is_calling=result.get("is_calling"),
        show_retry=result.get("show_retry"),
        show_call=result.get("show_call"),
    )
    return result


# --- Widgets ---


CANCEL_BUTTON = Button(
    text=Format("{cancel_btn_text}"),
    id="cancel_call",
    on_click=on_cancel_call,
    when="show_cancel",
)

CALL_BUTTON = Button(
    text=Format("{call_btn_text}"),
    id="call",
    on_click=on_call,
    when="show_call",
)

RETRY_BUTTON = Button(
    text=Format("{retry_btn_text}"),
    id="retry_call",
    on_click=on_retry,
    when="show_retry",
)

BACK_BUTTON = SwitchTo(
    text=Format("{back_btn_text}"),
    id="to_batch_list",
    state=ManagerSG.batch_list,
    when="show_back",
)
