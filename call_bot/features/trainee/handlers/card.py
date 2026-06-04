"""Card handlers — on_contact, on_call, on_refresh."""

from copy import replace

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import fire_and_forget_render
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.models.contact_phone import primary_phone
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import (
    CallHistoryRefresher,
    CardDataFetcher,
    ContactCaller,
)
from libs.common.phone import parse_uz_phone
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


async def handle_on_contact(
    *,
    bot: Bot,
    telegram_id: int,
    contact_id: int,
    callback_answer: CallbackAnswer,
    card_fetcher: CardDataFetcher,
    trainee_session: RedisTraineeSession,
    main_msg: MainMessageService,
    settings: Settings,
) -> None:
    """Extracted for direct test invocation. Tracks current_contact_id +
    paints the 💎/❓ tabs red (S60) on success."""
    data = None
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except* ContactNotFoundError:
        data = None
    if data is None:
        callback_answer.text = ContactCardTemplates.contact_not_found()
        return

    await trainee_session.save_current_contact_id(telegram_id, contact_id)
    fire_and_forget_render(bot, telegram_id, data, webapp_url=settings.call.webapp_url)
    await main_msg.sync_obzvon_anchor(telegram_id)  # card open → red
    logger.info(
        "obzvon_card_opened_blocked", telegram_id=telegram_id, contact_id=contact_id
    )


async def handle_on_call(
    *,
    bot: Bot,
    telegram_id: int,
    contact_id: int,
    callback_answer: CallbackAnswer,
    contact_caller: ContactCaller,
    card_fetcher: CardDataFetcher,
    webapp_url: str,
) -> None:
    """Initiate a call — but only if the primary number is Uzbek (dialable).

    Belt-and-braces on top of the assign_batch has_uz_phone filter: a stale
    open card could still show 📞 for a now-foreign-only contact. Extracted for
    direct test invocation (mirrors handle_on_contact).
    """
    data = await card_fetcher.get_card_data(telegram_id, contact_id)
    primary = primary_phone(data.phones)
    if parse_uz_phone(primary) is None:
        # Transient toast (no show_alert): auto-disappears, no OK button to tap.
        callback_answer.text = ContactCardTemplates.dial_not_uz()
        logger.info(
            "dial_blocked_no_uz_phone", telegram_id=telegram_id, contact_id=contact_id
        )
        return

    new_state = await contact_caller.call(telegram_id, contact_id, primary)
    fire_and_forget_render(
        bot, telegram_id, replace(data, call_state=new_state), webapp_url=webapp_url
    )
    if new_state.started_at is not None:
        callback_answer.text = ContactCardTemplates.call_initiated()


def create_card_router() -> Router:
    """Create contact card handler router."""
    router = Router(name="trainee_card")

    @router.callback_query(TraineeAction.filter(F.action == "contact"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_contact(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        """Show contact card."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        await handle_on_contact(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            contact_id=callback_data.contact_id,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            trainee_session=trainee_session,
            main_msg=main_msg,
            settings=settings,
        )

    @router.callback_query(TraineeAction.filter(F.action == "call"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_call(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        contact_caller: FromDishka[ContactCaller],
        card_fetcher: FromDishka[CardDataFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        """Initiate call for contact."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        await handle_on_call(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            contact_id=callback_data.contact_id,
            callback_answer=callback_answer,
            contact_caller=contact_caller,
            card_fetcher=card_fetcher,
            webapp_url=settings.call.webapp_url,
        )

    @router.callback_query(TraineeAction.filter(F.action == "refresh"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_refresh(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        history_refresher: FromDishka[CallHistoryRefresher],
        card_fetcher: FromDishka[CardDataFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        """Refresh call status — manual History API check."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        result = await history_refresher.refresh(telegram_id, contact_id)

        if result.too_early:
            callback_answer.text = ContactCardTemplates.refresh_too_early()
            return
        if result.still_calling:
            callback_answer.text = ContactCardTemplates.refresh_still_calling()
            return
        if result.api_error:
            callback_answer.text = ContactCardTemplates.refresh_api_error()
            return

        if result.state_changed:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            fire_and_forget_render(
                callback.bot,
                telegram_id,
                data,
                webapp_url=settings.call.webapp_url,
            )

    return router
