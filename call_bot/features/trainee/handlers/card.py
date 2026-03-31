"""Card handlers — on_contact, on_call, on_refresh."""

import time
from copy import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import (
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.models.enums import CallError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render import render_card
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.models.call_state import ContactState
from call_bot.repositories.protocols import ContactCallMarker, ContactDispositionWriter
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import (
    CallHistoryReader,
    CallInitiator,
    CardDataFetcher,
)
from libs.config import Settings
from libs.i18n import _lang_var
from libs.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)

_KYIV = ZoneInfo("Europe/Kyiv")


async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiator: CallInitiator,
) -> CallError | None:
    """Initiate call via Unitalk API. Returns CallError on failure, None on success."""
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
        logger.error("call_error", contact_id=contact_id, reason="sip_not_found")
        return CallError.SIP_NOT_FOUND
    except SipNotReadyError:
        logger.warning("call_error", contact_id=contact_id, reason="sip_not_ready")
        return CallError.SIP_BUSY
    except WrongPhoneError:
        logger.error("call_error_wrong_phone", contact_id=contact_id)
        return CallError.WRONG_PHONE
    except UnitalkError as exc:
        logger.error("unitalk_call_failed", contact_id=contact_id, error=str(exc))
        return CallError.API_DOWN

    return None


def create_card_router() -> Router:
    """Create contact card handler router."""
    router = Router(name="trainee_card")

    @router.callback_query(TraineeAction.filter(F.action == "contact"))
    @inject
    async def on_contact(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Show contact card."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id

        cid = callback_data.contact_id
        try:
            data = await card_fetcher.get_card_data(telegram_id, cid)
        except ContactNotFoundError:
            text = ContactCardTemplates.contact_not_found()
            await callback.answer(text, show_alert=True)
            return

        await render_card(callback.bot, telegram_id, data, session)
        await callback.answer()

    @router.callback_query(TraineeAction.filter(F.action == "call"))
    @inject
    async def on_call(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        call_initiator: FromDishka[CallInitiator],
        call_state: FromDishka[RedisCallState],
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],
        manager_reader: FromDishka[ManagerAuthChecker],
        call_marker: FromDishka[ContactCallMarker],
        disposition_writer: FromDishka[ContactDispositionWriter],
    ) -> None:
        """Initiate call for contact."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        manager = await manager_reader.get_by_telegram_id(telegram_id)
        trainee_sip = manager.sip_line if manager else None

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        phone = data.contact.phone

        error = await on_call_impl(
            sip_line=trainee_sip or settings.call.sip_line,
            phone=phone,
            contact_id=contact_id,
            telegram_id=telegram_id,
            call_initiator=call_initiator,
        )
        if error is not None:
            if error == CallError.WRONG_PHONE:
                await disposition_writer.move_to_trash(
                    contact_id, trash_reason="dead_number", trashed_by=0,
                )
            await call_state.set_error(telegram_id, contact_id, error)
            error_state = ContactState(before_call_error=error)
            await render_card(
                callback.bot,
                telegram_id,
                replace(data, call_state=error_state),
                session,
            )
            await callback.answer()
            return

        now = time.time()
        lang = _lang_var.get()
        await call_state.set_calling(telegram_id, contact_id, phone, now, lang=lang)

        calling_state = ContactState(started_at=now, phone=phone)
        await render_card(
            callback.bot,
            telegram_id,
            replace(data, call_state=calling_state),
            session,
        )

        await callback.answer(ContactCardTemplates.call_initiated())
        logger.info("call_initiated", contact_id=contact_id, telegram_id=telegram_id)

    @router.callback_query(TraineeAction.filter(F.action == "refresh"))
    @inject
    async def on_refresh(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        call_state: FromDishka[RedisCallState],
        call_history: FromDishka[CallHistoryReader],
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
        call_marker: FromDishka[ContactCallMarker],
    ) -> None:
        """Refresh call status — manual History API check."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        state = await call_state.get_state(telegram_id, contact_id)

        # Not in CALLING state (or already has result) — ignore
        if state.started_at is None or state.result is not None:
            await callback.answer()
            return

        # Too early — popup
        now = time.time()
        if now - state.started_at < 15:
            await callback.answer(
                ContactCardTemplates.refresh_too_early(),
                show_alert=True,
            )
            return

        # Query Unitalk History API
        phone = state.phone
        if not phone:
            logger.error("refresh_no_phone", contact_id=contact_id)
            await callback.answer()
            return

        # Convert to Kyiv time — Unitalk API uses Europe/Kyiv timezone
        started_kyiv = datetime.fromtimestamp(state.started_at, tz=_KYIV)
        date_from = (started_kyiv - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
        now_kyiv = datetime.now(tz=_KYIV)
        date_to = (now_kyiv + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")

        try:
            entries = await call_history.get_call_history(
                phone=phone,
                date_from=date_from,
                date_to=date_to,
            )
        except (UnitalkError, httpx.HTTPStatusError):
            logger.exception("history_check_failed", contact_id=contact_id)
            await callback.answer(
                ContactCardTemplates.refresh_api_error(),
                show_alert=True,
            )
            return

        # Filter by phone — exactPhone param does NOT work in Unitalk API
        # DB stores E.164 (+998...), Unitalk returns without plus (998...)
        phone_stripped = phone.lstrip("+")
        my_entries = [e for e in entries if phone_stripped in e.to]

        # Find final entry (newest first — Unitalk returns descending by id)
        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        if final is not None:
            # Result found — store and re-render
            assert final.state is not None  # guaranteed by finality check
            await call_state.set_result(
                telegram_id,
                contact_id,
                final.state,
                final.seconds_talk,
                cause=final.cause,
            )
            if final.state not in {"NOMONEY", "BUSYOUT"}:
                await call_marker.mark_called(contact_id, final.state)
            logger.info(
                "refresh_result_found",
                contact_id=contact_id,
                state=final.state,
                cause=final.cause,
            )
        elif my_entries:
            # Call still in progress
            await callback.answer(
                ContactCardTemplates.refresh_still_calling(),
                show_alert=True,
            )
            return
        else:
            # No entries for this phone — call lost
            await call_state.clear_calling(telegram_id, contact_id)
            logger.warning(
                "call_lost",
                contact_id=contact_id,
            )

        # Re-render card
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)
        await render_card(callback.bot, telegram_id, data, session)
        await callback.answer()

    return router
