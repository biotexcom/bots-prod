"""Contact card action handlers — call, retry, cancel."""

import time

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.common.active_pollers import cancel_poller
from call_bot.errors import (
    CallError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.dialog.windows.helpers import find_batch_entry
from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from call_bot.features.trainee.types import BatchEntry
from call_bot.services.protocols import CallInitiator, CallPollerEnsurer
from libs.common.notify_error import notify_error_topic
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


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
        sip_line=settings.call.sip_line,
        phone=phone,
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
        call_initiator=call_initiator,
    )
    if error is not None:
        entry = find_batch_entry(batch, contact_id)
        if entry is not None:
            entry["call_error"] = error.value
            if error == CallError.WRONG_PHONE:
                entry["unitalk_state"] = "WRONG_PHONE"

        if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
            assert callback.bot is not None
            await notify_error_topic(
                callback.bot,
                settings.call.topic_group_id,
                settings.call.error_topic_id,
                f"Call error: {error.value}, contact_id={contact_id}",
            )

        await dialog_manager.switch_to(ManagerSG.contact_card)
        return

    # Success — store call_initiated_at in batch entry + FSM context
    now = time.time()
    entry = find_batch_entry(batch, contact_id)
    if entry is not None:
        entry["call_initiated_at"] = now
        entry.pop("call_error", None)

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
        lang=_lang_var.get(),
    )

    await callback.answer(ContactCardTemplates.call_initiated())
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


def on_retry_impl(*, batch: list[BatchEntry], contact_id: int) -> None:
    """Reset batch entry for retry — pure logic, testable."""
    entry = find_batch_entry(batch, contact_id)
    if entry is not None:
        entry["unitalk_state"] = None
        entry.pop("call_initiated_at", None)
        entry.pop("seconds_talk", None)
        entry["retry_count"] = entry.get("retry_count", 0) + 1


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

    entry = find_batch_entry(batch, contact_id)
    retry_count = entry.get("retry_count", 0) if entry else 0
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
    entry = find_batch_entry(batch, contact_id)
    if entry is not None:
        entry.pop("call_initiated_at", None)
        entry.pop("call_error", None)

    # Clear call_initiated_at in FSM state
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=None)

    logger.info("call_cancelled_by_trainee", contact_id=contact_id)
    await dialog_manager.switch_to(ManagerSG.contact_card)
