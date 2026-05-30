"""Batch handlers — on_back, on_new_batch, on_refresh_batch.

Phase S5b: onboarding removed. on_understood handler dropped (no more
"Понял" button). `/start` installs the main message directly with the
batch keyboard attached.
"""

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import (
    _DEFAULT_STATE,
    _is_processed,
    fire_and_forget_batch_render,
    render_batch_list,
)
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.batch_service import BatchService
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import BatchFetcher
from libs.config import Settings

logger = structlog.get_logger(__name__)


async def handle_on_back(
    *,
    bot: Bot,
    telegram_id: int,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    main_msg: MainMessageService,
    settings: Settings,
) -> None:
    """Return to the batch list from a card. Clears the card pointer and
    resets the tab block to blue (S60). Extracted for direct test invocation."""
    await trainee_session.save_current_contact_id(telegram_id, None)
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())

    batch = await trainee_session.get_batch(telegram_id)
    main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if batch is not None and main_msg_id is not None:
        states = await call_state.get_batch_states(telegram_id, batch)
        fresh = await trainee_session.get_batch_ad_fresh(telegram_id)
        fire_and_forget_batch_render(
            bot,
            telegram_id,
            batch,
            states,
            main_msg_id,
            webapp_url=settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh),
        )
    logger.info("obzvon_back_to_list_unblocked", telegram_id=telegram_id)


def create_batch_router() -> Router:
    """Create batch list handler router."""
    router = Router(name="trainee_batch")

    @router.callback_query(TraineeAction.filter(F.action == "back"))
    @inject
    async def on_back(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        """Return to batch list from contact card."""
        assert callback.bot is not None
        await handle_on_back(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            trainee_session=trainee_session,
            call_state=call_state,
            main_msg=main_msg,
            settings=settings,
        )

    @router.callback_query(TraineeAction.filter(F.action == "new_batch"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_new_batch(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        """Release old batch, fetch next batch and render."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        # Server-side guard: block if not all contacts processed
        batch = await trainee_session.get_batch(telegram_id)
        if batch:
            states = await call_state.get_batch_states(telegram_id, batch)
            if not all(_is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch):
                logger.warning("new_batch_blocked", telegram_id=telegram_id)
                return

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            result = await batch_service.release_and_get_batch(
                telegram_id=telegram_id,
                last_contact_id=last_id,
            )
        except BatchExhaustedError:
            callback_answer.text = BatchListTemplates.batch_empty()
            return

        await call_state.reset(telegram_id)
        contacts = result.contacts
        batch = [c.id for c in contacts]
        fresh = BatchService.fresh_ad_ids(contacts)
        await trainee_session.save_batch(telegram_id, batch, result.cursor)
        await trainee_session.save_batch_ad_fresh(telegram_id, fresh)
        logger.info(
            "new_batch_loaded",
            telegram_id=telegram_id,
            batch_size=len(batch),
            last_contact_id=result.cursor,
        )

        main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
        if main_msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot,
                telegram_id,
                batch,
                states,
                main_msg_id,
                webapp_url=settings.call.webapp_url,
                fresh_ad_ids=frozenset(fresh),
            )

    @router.callback_query(TraineeAction.filter(F.action == "refresh_batch"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_refresh_batch(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        """Retry loading contacts when none were available."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            result = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            callback_answer.text = BatchListTemplates.batch_empty()
            return

        contacts = result.contacts
        batch = [c.id for c in contacts]
        fresh = BatchService.fresh_ad_ids(contacts)
        await trainee_session.save_batch(telegram_id, batch, result.cursor)
        await trainee_session.save_batch_ad_fresh(telegram_id, fresh)

        main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
        if main_msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot,
                telegram_id,
                batch,
                states,
                main_msg_id,
                webapp_url=settings.call.webapp_url,
                fresh_ad_ids=frozenset(fresh),
            )

    return router
