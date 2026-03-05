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
from call_bot.services.protocols import (
    CallHistoryChecker,
    CallInitiator,
    WebhookResultConsumer,
    WebhookResultPeeker,
    WebhookResultWriter,
)

logger = structlog.get_logger(__name__)

_RETRYABLE_STATES = frozenset({"BUSY", "NO_ANSWER", "CANCEL"})
_MAX_RETRIES = 2
_POLL_INTERVAL = 30  # seconds between polls
_MAX_POLL_DURATION = 1800  # 30 min max polling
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
            entry["unitalk_state"] = r.unitalk_state
            entry["seconds_talk"] = r.seconds_talk

    # Find this contact's entry
    unitalk_state: str | None = None
    seconds_talk: int = 0
    call_initiated_at: float | None = None
    retry_count: int = 0
    for entry in batch:
        if entry["contact_id"] == contact_id:
            unitalk_state = entry.get("unitalk_state")
            seconds_talk = entry.get("seconds_talk", 0)
            call_initiated_at = entry.get("call_initiated_at")
            retry_count = entry.get("retry_count", 0)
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
            "result_text": result_text,
        }

    # CALLING state (call_initiated_at set, waiting for result)
    if call_initiated_at is not None:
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
            "calling_text": ManagerTemplates.call_in_progress(),
        }

    # INITIAL state -- show call button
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
        show_retry=result.get("show_retry"),
        show_call=result.get("show_call"),
    )
    return result


# --- Polling fallback ---


async def _await_call_result(
    *,
    telegram_id: int,
    contact_id: int,
    phone: str,
    call_initiated_at: float,
    result_peeker: WebhookResultPeeker,
    history_checker: CallHistoryChecker,
    bg: BaseDialogManager,
    result_writer: WebhookResultWriter | None = None,
    poll_interval: float = _POLL_INTERVAL,
) -> None:
    """Poll for call result — fallback when webhook is lost.

    Loop:
    1. Peek Redis (webhook may have arrived) — does NOT consume
    2. If empty, check pull API
    3. If pull API found result, write to Redis + bg.update()
    """
    logger.info("poll_started", contact_id=contact_id, telegram_id=telegram_id)
    deadline = time.time() + _MAX_POLL_DURATION
    while time.time() < deadline:
        await asyncio.sleep(poll_interval)
        try:
            # 1. Peek Redis — webhook may have arrived
            results = await result_peeker.peek_results(telegram_id)
            if contact_id in results:
                logger.info("poll_webhook_found", contact_id=contact_id)
                with contextlib.suppress(Exception):
                    await bg.update({})
                return

            # 2. Check pull API — call completed but webhook lost?
            history = await history_checker.check_call_history(
                phone=phone,
                since=call_initiated_at,
            )
            if history is not None:
                logger.info(
                    "poll_api_found",
                    contact_id=contact_id,
                    unitalk_state=history.unitalk_state,
                )
                # Write result to Redis for getter to consume
                if result_writer is not None:
                    await result_writer.store_result(
                        telegram_id=telegram_id,
                        contact_id=contact_id,
                        unitalk_state=history.unitalk_state,
                        seconds_talk=history.seconds_talk,
                    )
                with contextlib.suppress(Exception):
                    await bg.update({})
                return

            # 3. Call still active — continue polling
        except asyncio.CancelledError:
            raise  # Always re-raise CancelledError (per async skill)
        except Exception:
            logger.warning("poll_error", contact_id=contact_id)
            # Continue polling on transient error

    # Timeout — write not_reached and trigger redraw
    logger.warning("poll_timeout", contact_id=contact_id)
    if result_writer is not None:
        with contextlib.suppress(Exception):
            await result_writer.store_result(
                telegram_id=telegram_id,
                contact_id=contact_id,
                unitalk_state="timeout",
                seconds_talk=0,
            )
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
    history_checker: FromDishka[CallHistoryChecker],
    result_peeker: FromDishka[WebhookResultPeeker],
    result_writer: FromDishka[WebhookResultWriter],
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
    now = time.time()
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

    # Launch polling fallback (replaces _delayed_redraw)
    bg = dialog_manager.bg()
    task = asyncio.create_task(
        _await_call_result(
            telegram_id=callback.from_user.id,
            contact_id=contact_id,
            phone=phone,
            call_initiated_at=now,
            result_peeker=result_peeker,
            result_writer=result_writer,
            history_checker=history_checker,
            bg=bg,
        )
    )
    _pending.add(task)
    task.add_done_callback(_pending.discard)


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


async def on_retry(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """on_click for retry button — reset to INITIAL."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    on_retry_impl(batch=batch, contact_id=contact_id)
    logger.info(
        "retry_call",
        contact_id=contact_id,
        retry_count=next(
            (e.get("retry_count", 0) for e in batch if e["contact_id"] == contact_id),
            0,
        ),
    )


# --- Widgets ---


CALL_BUTTON = Button(
    text=Const(ManagerTemplates.btn_call()),
    id="call",
    on_click=on_call,
    when="show_call",
)

RETRY_BUTTON = Button(
    text=Const(ManagerTemplates.btn_retry_call()),
    id="retry_call",
    on_click=on_retry,
    when="show_retry",
)

BACK_BUTTON = SwitchTo(
    text=Const(ManagerTemplates.btn_back()),
    id="to_batch_list",
    state=ManagerSG.batch_list,
    when="show_back",
)
