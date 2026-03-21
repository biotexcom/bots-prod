"""Card handlers — on_contact, on_call, on_retry."""

import time
from copy import replace

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.common.active_pollers import cancel_poller
from call_bot.errors import (
    CallError,
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render import render_card
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.models.call_state import ContactState
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import (
    CallInitiator,
    CallPollerEnsurer,
    CardDataFetcher,
)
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
        logger.warning("call_error", contact_id=contact_id, reason="sip_not_found")
        return CallError.SIP_NOT_FOUND
    except SipNotReadyError:
        logger.warning("call_error", contact_id=contact_id, reason="sip_not_ready")
        return CallError.SIP_BUSY
    except WrongPhoneError:
        logger.warning("call_error", contact_id=contact_id, reason="wrong_phone")
        return CallError.WRONG_PHONE
    except UnitalkError as exc:
        logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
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
        poller_ensurer: FromDishka[CallPollerEnsurer],
        settings: FromDishka[Settings],
    ) -> None:
        """Initiate call for contact."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        phone = data.contact.phone

        error = await on_call_impl(
            sip_line=settings.call.sip_line,
            phone=phone,
            contact_id=contact_id,
            telegram_id=telegram_id,
            call_initiator=call_initiator,
        )
        if error is not None:
            await call_state.set_error(telegram_id, contact_id, error)
            if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
                await notify_error_topic(
                    callback.bot,
                    settings.call.topic_group_id,
                    settings.call.error_topic_id,
                    f"Call error: {error.value}, contact_id={contact_id}",
                )
            error_state = ContactState(
                before_call_error=error,
                retry_count=data.call_state.retry_count,
            )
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

        cancel_poller(contact_id)
        poller_ensurer.ensure_polling(
            contact_id=contact_id,
            phone=phone,
            telegram_id=telegram_id,
            call_initiated_at=now,
            lang=_lang_var.get(),
        )

        calling_state = ContactState(
            started_at=now,
            phone=phone,
            retry_count=data.call_state.retry_count,
        )
        await render_card(
            callback.bot,
            telegram_id,
            replace(data, call_state=calling_state),
            session,
        )

        await callback.answer(ContactCardTemplates.call_initiated())
        logger.info("call_initiated", contact_id=contact_id, telegram_id=telegram_id)

    @router.callback_query(TraineeAction.filter(F.action == "retry"))
    @inject
    async def on_retry(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        call_initiator: FromDishka[CallInitiator],
        call_state: FromDishka[RedisCallState],
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
        poller_ensurer: FromDishka[CallPollerEnsurer],
        settings: FromDishka[Settings],
    ) -> None:
        """Retry call — increment retry_count, clear state, call again."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        await call_state.prepare_retry(telegram_id, contact_id)
        cancel_poller(contact_id)

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        phone = data.contact.phone

        error = await on_call_impl(
            sip_line=settings.call.sip_line,
            phone=phone,
            contact_id=contact_id,
            telegram_id=telegram_id,
            call_initiator=call_initiator,
        )
        if error is not None:
            await call_state.set_error(telegram_id, contact_id, error)
            if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
                await notify_error_topic(
                    callback.bot,
                    settings.call.topic_group_id,
                    settings.call.error_topic_id,
                    f"Retry error: {error.value}, contact_id={contact_id}",
                )
            error_state = ContactState(
                before_call_error=error,
                retry_count=data.call_state.retry_count,
            )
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
        poller_ensurer.ensure_polling(
            contact_id=contact_id,
            phone=phone,
            telegram_id=telegram_id,
            call_initiated_at=now,
            lang=_lang_var.get(),
        )

        calling_state = ContactState(
            started_at=now,
            phone=phone,
            retry_count=data.call_state.retry_count,
        )
        await render_card(
            callback.bot,
            telegram_id,
            replace(data, call_state=calling_state),
            session,
        )
        await callback.answer(ContactCardTemplates.call_initiated())
        logger.info("retry_call", contact_id=contact_id, telegram_id=telegram_id)

    return router
