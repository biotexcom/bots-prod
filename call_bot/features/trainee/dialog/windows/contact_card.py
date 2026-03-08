"""Contact card window -- stateful call flow via Unitalk."""

import time

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, SwitchTo
from aiogram_dialog.widgets.text import Format
from dishka.integrations.aiogram_dialog import FromDishka, inject
from redis.exceptions import RedisError

from call_bot.common.active_pollers import cancel_poller
from call_bot.common.notify_error import notify_error_topic
from call_bot.config import Settings
from call_bot.errors import (
    CallError,
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.features.trainee.types import BatchEntry, ContactCardData
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.services.protocols import (
    CallInitiator,
    CallPollerEnsurer,
    WebhookResultConsumer,
)

logger = structlog.get_logger(__name__)

_RETRYABLE_STATES = frozenset({"BUSY", "NOANSWER", "FAIL"})
_MAX_RETRIES = 1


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
        return {
            "contact_id": contact_id,
            "phone": "",
            "name": "",
            "card_text": ManagerTemplates.contact_not_found(),
            "has_result": True,
            "result_text": "",  # Required by Format("{result_text}", when="has_result")
            "show_call": False,
            "show_retry": False,
            "is_calling": False,
            "show_back": True,
            "show_cancel": False,
            "call_btn_text": "",
            "cancel_btn_text": ManagerTemplates.btn_reset_waiting(),
            "retry_btn_text": ManagerTemplates.btn_retry_call(),
            "back_btn_text": ManagerTemplates.btn_back(),
        }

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

    # Find this contact's entry
    unitalk_state: str | None = None
    seconds_talk: int = 0
    call_initiated_at: float | None = None
    retry_count: int = 0
    call_error: str | None = None
    for entry in batch:
        if entry["contact_id"] == contact_id:
            unitalk_state = entry.get("unitalk_state")
            seconds_talk = entry.get("seconds_talk", 0)
            call_initiated_at = entry.get("call_initiated_at")
            retry_count = entry.get("retry_count", 0)
            call_error = entry.get("call_error")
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

    # DONE states (unitalk_state is set)
    if unitalk_state is not None:
        result_text = ManagerTemplates.call_result_text(
            unitalk_state=unitalk_state,
            seconds_talk=seconds_talk,
        )
        show_retry = unitalk_state in _RETRYABLE_STATES and retry_count < _MAX_RETRIES
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": True,
            "show_call": False,
            "show_retry": show_retry,
            "is_calling": False,
            "show_back": True,
            "show_cancel": False,
            "result_text": result_text,
            "call_btn_text": "",
            "cancel_btn_text": ManagerTemplates.btn_reset_waiting(),
            "retry_btn_text": ManagerTemplates.btn_retry_call(),
            "back_btn_text": ManagerTemplates.btn_back(),
        }

    # ERROR state (SIP error written by on_call, no webhook result yet)
    if call_error is not None and unitalk_state is None:
        error_text = ManagerTemplates.call_error_text(call_error)
        show_call = call_error != "wrong_phone"
        btn_text = ""
        if show_call:
            btn_text = (
                ManagerTemplates.btn_retry_call()
                if retry_count > 0
                else ManagerTemplates.btn_call()
            )
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": True,
            "result_text": error_text,
            "show_call": show_call,
            "show_retry": False,
            "is_calling": False,
            "show_back": True,
            "show_cancel": False,
            "call_btn_text": btn_text,
            "cancel_btn_text": ManagerTemplates.btn_reset_waiting(),
            "retry_btn_text": ManagerTemplates.btn_retry_call(),
            "back_btn_text": ManagerTemplates.btn_back(),
        }

    # CALLING state (call_initiated_at set, waiting for result)
    if call_initiated_at is not None:
        # Ensure poller is running (first call or lazy restart after bot restart)
        if poller_ensurer is not None:
            poller_ensurer.ensure_polling(
                contact_id=contact_id,
                phone=contact.phone,
                telegram_id=telegram_id,
                call_initiated_at=call_initiated_at,
            )
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": False,
            "show_call": False,
            "show_retry": False,
            "is_calling": True,
            "show_back": False,
            "show_cancel": True,
            "calling_text": ManagerTemplates.call_in_progress(),
            "call_btn_text": "",
            "cancel_btn_text": ManagerTemplates.btn_reset_waiting(),
            "retry_btn_text": ManagerTemplates.btn_retry_call(),
            "back_btn_text": ManagerTemplates.btn_back(),
        }

    # INITIAL state -- show call button
    btn_text = (
        ManagerTemplates.btn_retry_call()
        if retry_count > 0
        else ManagerTemplates.btn_call()
    )
    return {
        "contact_id": contact.id,
        "phone": contact.phone,
        "name": contact.name or contact.phone,
        "card_text": card_text,
        "has_result": False,
        "show_call": True,
        "show_retry": False,
        "is_calling": False,
        "show_back": True,
        "show_cancel": False,
        "call_btn_text": btn_text,
        "cancel_btn_text": ManagerTemplates.btn_reset_waiting(),
        "retry_btn_text": ManagerTemplates.btn_retry_call(),
        "back_btn_text": ManagerTemplates.btn_back(),
    }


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


# --- Call handler ---


async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiator: CallInitiator,
) -> CallError | None:
    """Initiate call via Unitalk API.

    Returns CallError on failure, None on success.
    """
    if sip_line is None:
        logger.warning("call_error", contact_id=contact_id, reason="no_sip_line")
        return CallError.SIP_NOT_FOUND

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
        return CallError.SIP_NOT_FOUND
    except SipNotReadyError:
        logger.warning(
            "call_error",
            contact_id=contact_id,
            sip=sip_line,
            reason="sip_not_ready",
        )
        return CallError.SIP_BUSY
    except WrongPhoneError:
        logger.warning("call_error", contact_id=contact_id, reason="wrong_phone")
        return CallError.WRONG_PHONE
    except UnitalkError as exc:
        logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
        return CallError.API_DOWN

    return None


async def _handle_call_attempt(
    *,
    callback: CallbackQuery,
    dialog_manager: DialogManager,
    batch: list[BatchEntry],
    contact_id: int,
    phone: str,
    call_initiator: CallInitiator,
    settings: Settings,
    poller_ensurer: CallPollerEnsurer,
) -> None:
    """Initiate call and handle result — shared by on_call and on_retry."""
    error = await on_call_impl(
        sip_line=settings.sip_line,
        phone=phone,
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
        call_initiator=call_initiator,
    )
    if error is not None:
        for entry in batch:
            if entry["contact_id"] == contact_id:
                entry["call_error"] = error.value
                if error == CallError.WRONG_PHONE:
                    entry["unitalk_state"] = "WRONG_PHONE"
                break

        if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
            assert callback.bot is not None
            await notify_error_topic(
                callback.bot,
                settings,
                f"Call error: {error.value}, contact_id={contact_id}",
            )

        await dialog_manager.switch_to(ManagerSG.contact_card)
        return

    # Success — store call_initiated_at in batch entry + FSM context
    now = time.time()
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_initiated_at"] = now
            entry.pop("call_error", None)
            break

    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=now)

    # Launch poller as webhook fallback
    cancel_poller(contact_id)  # cancel stale poller if any
    poller_ensurer.ensure_polling(
        contact_id=contact_id,
        phone=phone,
        telegram_id=callback.from_user.id,
        call_initiated_at=now,
    )

    await callback.answer(ManagerTemplates.call_initiated())
    logger.info(
        "call_initiated_by_trainee",
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
    )


@inject
async def on_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
    settings: FromDishka[Settings],
    poller_ensurer: FromDishka[CallPollerEnsurer],
) -> None:
    """DI-wired on_click for call button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    phone: str = dialog_manager.dialog_data["phone"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    await _handle_call_attempt(
        callback=callback,
        dialog_manager=dialog_manager,
        batch=batch,
        contact_id=contact_id,
        phone=phone,
        call_initiator=call_initiator,
        settings=settings,
        poller_ensurer=poller_ensurer,
    )


# --- Retry handler ---


def on_retry_impl(*, batch: list[BatchEntry], contact_id: int) -> None:
    """Reset batch entry for retry — pure logic, testable."""
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["unitalk_state"] = None
            entry.pop("call_initiated_at", None)
            entry.pop("seconds_talk", None)
            entry["retry_count"] = entry.get("retry_count", 0) + 1
            break


@inject
async def on_retry(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
    settings: FromDishka[Settings],
    poller_ensurer: FromDishka[CallPollerEnsurer],
) -> None:
    """on_click for retry button — reset state and immediately call again."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    phone: str = dialog_manager.dialog_data["phone"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    on_retry_impl(batch=batch, contact_id=contact_id)
    cancel_poller(contact_id)

    retry_count = next(
        (e.get("retry_count", 0) for e in batch if e["contact_id"] == contact_id),
        0,
    )
    logger.info("retry_call", contact_id=contact_id, retry_count=retry_count)

    await _handle_call_attempt(
        callback=callback,
        dialog_manager=dialog_manager,
        batch=batch,
        contact_id=contact_id,
        phone=phone,
        call_initiator=call_initiator,
        settings=settings,
        poller_ensurer=poller_ensurer,
    )


# --- Cancel call handler ---


async def on_cancel_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """Cancel waiting for call result — return to initial state."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]

    # Cancel poller
    cancel_poller(contact_id)

    # Clear call_initiated_at in batch entry
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry.pop("call_initiated_at", None)
            entry.pop("call_error", None)
            break

    # Clear call_initiated_at in FSM state
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=None)

    logger.info("call_cancelled_by_trainee", contact_id=contact_id)
    await dialog_manager.switch_to(ManagerSG.contact_card)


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
