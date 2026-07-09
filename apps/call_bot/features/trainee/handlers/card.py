"""Card handlers — on_contact, on_call, on_refresh."""

from copy import replace

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.features.trainee.render_card import fire_and_forget_render
from apps.call_bot.features.trainee.templates import (
    BatchListTemplates,
    ContactCardTemplates,
)
from apps.call_bot.models.contact_phone import primary_phone
from apps.call_bot.models.enums import CallError
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import (
    CallHistoryRefresher,
    CardDataFetcher,
    ContactCaller,
)
from libs.core.config import Settings
from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)


async def handle_on_contact(  # noqa: PLR0913
    *,
    bot: Bot,
    telegram_id: int,
    contact_id: int,
    callback_answer: CallbackAnswer,
    card_fetcher: CardDataFetcher,
    trainee_session: RedisTraineeSession,
    main_msg: MainMessageService,
    settings: Settings,
    gate: ObzvonGateReader,
) -> None:
    """Extracted for direct test invocation. Tracks current_contact_id +
    paints the 💎/❓ tabs red (S60) on success. When the obzvon is locked by the
    potential-roster gate, the card does NOT open — a toast points to the
    Потенциальные tab (Feature 2)."""
    if await gate.is_obzvon_locked(telegram_id):
        callback_answer.text = BatchListTemplates.obzvon_locked()
        logger.info(
            "obzvon_lock_blocked", telegram_id=telegram_id, surface="on_contact"
        )
        return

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
    gate: ObzvonGateReader,
) -> None:
    """Initiate a call to the contact's primary number.

    обзвон membership already requires a Uzbek phone (has_uz_phone) and ⭐ is
    forced onto a UZ number, so the dialed primary is always UZ. Telephony is the
    final arbiter of reachability — a bad number comes back as a failed call
    (Wrong phone), which the trainee can then send to trash via the disposition
    path; no pre-dial popup guard. Extracted for direct test invocation (mirrors
    handle_on_contact).

    Defensive obzvon-lock guard (edge e): if the lock flipped while the card was
    open, a tap on 📞 does NOT dial — toast points to the Потенциальные tab.
    """
    if await gate.is_obzvon_locked(telegram_id):
        callback_answer.text = BatchListTemplates.obzvon_locked()
        logger.info("obzvon_lock_blocked", telegram_id=telegram_id, surface="on_call")
        return

    data = await card_fetcher.get_card_data(telegram_id, contact_id)
    primary = primary_phone(data.phones)
    new_state = await contact_caller.call(telegram_id, contact_id, primary)
    fire_and_forget_render(
        bot, telegram_id, replace(data, call_state=new_state), webapp_url=webapp_url
    )
    if new_state.started_at is not None:
        callback_answer.text = ContactCardTemplates.call_initiated()
    elif new_state.before_call_error == CallError.WRONG_PHONE:
        callback_answer.text = ContactCardTemplates.wrong_phone_trashed()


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
        gate: FromDishka[ObzvonGateReader],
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
            gate=gate,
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
        gate: FromDishka[ObzvonGateReader],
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
            gate=gate,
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
            fire_and_forget_render(
                callback.bot,
                telegram_id,
                data,
                webapp_url=settings.call.webapp_url,
            )

    return router
