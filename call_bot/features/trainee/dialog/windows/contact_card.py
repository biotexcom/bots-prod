"""Contact card window -- stateful call flow via Unitalk."""

import asyncio
import contextlib
import time

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.api.protocols.manager import BaseDialogManager
from aiogram_dialog.widgets.kbd import Button, SwitchTo
from aiogram_dialog.widgets.text import Const
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.errors import (
    ContactNotFoundError,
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

_CALL_TIMEOUT = 60
_pending: set[asyncio.Task[None]] = set()


# --- Getter ---


async def contact_card_getter_impl(
    *,
    contact_id: int,
    reader: ContactByIdReader,
    batch: list[BatchEntry],
    result_store: WebhookResultConsumer,
    telegram_id: int,
    now: float | None = None,
) -> dict[str, object]:
    """Load contact by id and determine card state (pure logic).

    Card states (determined by batch entry flags):
    - DONE: call_state is set -> show result text
    - CALLING: call_initiated_at set, elapsed < 60s -> no buttons
    - MANUAL: call_initiated_at set, elapsed >= 60s -> reached/not reached buttons
    - INITIAL: no call_initiated_at, no call_state -> call button
    """
    try:
        contact = await reader.get_by_id(contact_id)
    except ContactNotFoundError:
        return {
            "contact_id": contact_id,
            "phone": "",
            "name": "",
            "card_text": ManagerTemplates.contact_not_found(),
            "has_result": True,
            "result_text": "",  # Required by Format("{result_text}", when="has_result")
            "show_call": False,
            "show_manual": False,
            "is_calling": False,
            "show_back": True,
        }

    # Merge pending webhook results
    try:
        results = await result_store.consume_results(telegram_id)
    except Exception:
        logger.warning("consume_results_failed", telegram_id=telegram_id)
        results = {}
    for entry in batch:
        cid = entry["contact_id"]
        if (r := results.get(cid)) is not None:
            entry["call_state"] = r.call_state
            entry["seconds_talk"] = r.seconds_talk

    # Find this contact's entry
    call_state: str | None = None
    seconds_talk: int = 0
    call_initiated_at: float | None = None
    for entry in batch:
        if entry["contact_id"] == contact_id:
            call_state = entry.get("call_state")
            seconds_talk = entry.get("seconds_talk", 0)
            call_initiated_at = entry.get("call_initiated_at")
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

    # Determine card state
    if call_state is not None:
        # DONE state
        result_text = ManagerTemplates.call_result_text(
            call_state=call_state,
            seconds_talk=seconds_talk,
        )
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": True,
            "show_call": False,
            "show_manual": False,
            "is_calling": False,
            "show_back": True,
            "result_text": result_text,
        }

    if call_initiated_at is not None:
        current = now if now is not None else time.monotonic()
        elapsed = current - call_initiated_at
        if elapsed < _CALL_TIMEOUT:
            # CALLING state -- no buttons, show calling text
            return {
                "contact_id": contact.id,
                "phone": contact.phone,
                "name": contact.name or contact.phone,
                "card_text": card_text,
                "has_result": False,
                "show_call": False,
                "show_manual": False,
                "is_calling": True,
                "show_back": False,
                "calling_text": ManagerTemplates.call_in_progress(),
            }
        # MANUAL state -- show reached/not reached buttons
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": False,
            "show_call": False,
            "show_manual": True,
            "is_calling": False,
            "show_back": True,
            "manual_text": ManagerTemplates.call_manual_prompt(),
        }

    # INITIAL state -- show call button
    return {
        "contact_id": contact.id,
        "phone": contact.phone,
        "name": contact.name or contact.phone,
        "card_text": card_text,
        "has_result": False,
        "show_call": True,
        "show_manual": False,
        "is_calling": False,
        "show_back": True,
    }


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
        show_manual=result.get("show_manual"),
        show_call=result.get("show_call"),
    )
    return result


# --- Background redraw ---


async def _delayed_redraw(bg: BaseDialogManager, delay: float) -> None:
    """Sleep then trigger background dialog redraw (best-effort)."""
    await asyncio.sleep(delay)
    with contextlib.suppress(Exception):
        await bg.update({})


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
        logger.warning("call_error", contact_id=contact_id, reason="no_sip_line")
        return ManagerTemplates.call_error_no_sip()

    try:
        await call_initiator.direct_call(
            sip=sip_line,
            number=phone,
            meta=f"{contact_id}:{telegram_id}",
        )
    except SipNotFoundError:
        logger.warning(
            "call_error",
            contact_id=contact_id,
            sip=sip_line,
            reason="sip_not_found",
        )
        return ManagerTemplates.call_error_no_sip()
    except SipNotReadyError:
        logger.warning(
            "call_error",
            contact_id=contact_id,
            sip=sip_line,
            reason="sip_not_ready",
        )
        return ManagerTemplates.call_error_sip_busy()
    except WrongPhoneError:
        logger.warning("call_error", contact_id=contact_id, reason="wrong_phone")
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
        # ERROR state -- toast error, call button stays (can retry)
        await callback.answer(error, show_alert=True)
        return

    # Success -- store call_initiated_at in batch entry + FSM context
    now = time.monotonic()
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_initiated_at"] = now
            break

    # Persist in FSM context (survives RESET_STACK from /start)
    # middleware_data["state"] is absent during bg.update() redraw
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=now)

    await callback.answer(ManagerTemplates.call_initiated())
    logger.info(
        "call_initiated_by_trainee",
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
    )

    # Schedule 60s background redraw for CALLING -> MANUAL transition
    bg = dialog_manager.bg()
    task = asyncio.create_task(_delayed_redraw(bg, _CALL_TIMEOUT))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


# --- Result handlers ---


async def _record_result(call_state: str, dialog_manager: DialogManager) -> None:
    """Update call_state in FSM batch, clear timer, switch to batch list."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_state"] = call_state
            entry.pop("call_initiated_at", None)
            break
    # Clear call protection from FSM context (call is done)
    # middleware_data["state"] is absent during bg.update() redraw
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=None)
    logger.info("result_recorded", contact_id=contact_id, call_state=call_state)
    await dialog_manager.switch_to(ManagerSG.batch_list)


async def on_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """on_click for reached button."""
    await _record_result("reached", dialog_manager)


async def on_not_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """on_click for not reached button."""
    await _record_result("not_reached", dialog_manager)


# --- Widgets ---


CALL_BUTTON = Button(
    text=Const(ManagerTemplates.btn_call()),
    id="call",
    on_click=on_call,
    when="show_call",
)

REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_reached()),
    id="reached",
    on_click=on_reached,
    when="show_manual",
)

NOT_REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_not_reached()),
    id="not_reached",
    on_click=on_not_reached,
    when="show_manual",
)

BACK_BUTTON = SwitchTo(
    text=Const(ManagerTemplates.btn_back()),
    id="to_batch_list",
    state=ManagerSG.batch_list,
    when="show_back",
)
