"""Batch handlers — on_understood, on_back, on_new_batch, on_refresh_batch."""

import structlog
from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import (
    _DEFAULT_STATE,
    _is_processed,
    build_batch_keyboard,
    format_batch_text,
    render_batch_list,
)
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher

logger = structlog.get_logger(__name__)


def create_batch_router() -> Router:
    """Create batch list handler router."""
    router = Router(name="trainee_batch")

    @router.callback_query(TraineeAction.filter(F.action == "understood"))
    @inject
    async def on_understood(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        """User acknowledged onboarding — resume existing or load new batch."""
        assert callback.bot is not None
        assert isinstance(callback.message, Message)
        telegram_id = callback.from_user.id

        # Remove "Понятно" keyboard from current message
        await callback.message.edit_reply_markup(reply_markup=None)

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=BatchListTemplates.btn_refresh_batch(),
                            callback_data=TraineeAction(
                                action="refresh_batch",
                            ).pack(),
                        ),
                    ],
                ],
            )
            new_msg = await callback.bot.send_message(
                telegram_id,
                BatchListTemplates.batch_no_free_contacts(),
                reply_markup=kb,
            )
            await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
            await trainee_session.track_msg_id(telegram_id, new_msg.message_id)
            await callback.answer()
            return

        batch = [c.id for c in contacts]
        last_contact_id = contacts[-1].id
        await trainee_session.save_batch(telegram_id, batch, last_contact_id)
        logger.info(
            "batch_loaded",
            telegram_id=telegram_id,
            batch_size=len(batch),
            last_contact_id=last_contact_id,
        )

        states = await call_state.get_batch_states(telegram_id, batch)
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(batch, states, flags.all_processed)
        new_msg = await callback.bot.send_message(
            telegram_id,
            text,
            reply_markup=kb,
        )
        await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
        await trainee_session.track_msg_id(telegram_id, new_msg.message_id)
        await callback.answer()

    @router.callback_query(TraineeAction.filter(F.action == "back"))
    @inject
    async def on_back(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
    ) -> None:
        """Return to batch list from contact card."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        batch = await trainee_session.get_batch(telegram_id)
        msg_id = await trainee_session.get_msg_id(telegram_id)
        if batch is not None and msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot,
                telegram_id,
                batch,
                states,
                msg_id,
                trainee_session,
            )
        await callback.answer()

    @router.callback_query(TraineeAction.filter(F.action == "new_batch"))
    @inject
    async def on_new_batch(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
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
                await callback.answer()
                return

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.release_and_get_batch(
                telegram_id=telegram_id,
                last_contact_id=last_id,
            )
        except BatchExhaustedError:
            await callback.answer(
                BatchListTemplates.batch_empty(),
                show_alert=False,
            )
            return

        await call_state.reset(telegram_id)
        batch = [c.id for c in contacts]
        last_contact_id = contacts[-1].id
        await trainee_session.save_batch(telegram_id, batch, last_contact_id)
        logger.info(
            "new_batch_loaded",
            telegram_id=telegram_id,
            batch_size=len(batch),
            last_contact_id=last_contact_id,
        )

        msg_id = await trainee_session.get_msg_id(telegram_id)
        if msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot,
                telegram_id,
                batch,
                states,
                msg_id,
                trainee_session,
            )
        await callback.answer()

    @router.callback_query(TraineeAction.filter(F.action == "refresh_batch"))
    @inject
    async def on_refresh_batch(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        """Retry loading contacts when none were available."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            await callback.answer(
                BatchListTemplates.batch_empty(),
                show_alert=False,
            )
            return

        batch = [c.id for c in contacts]
        last_contact_id = contacts[-1].id
        await trainee_session.save_batch(telegram_id, batch, last_contact_id)

        msg_id = await trainee_session.get_msg_id(telegram_id)
        if msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot,
                telegram_id,
                batch,
                states,
                msg_id,
                trainee_session,
            )
        await callback.answer()

    return router
