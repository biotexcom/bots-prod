"""Batch handlers — on_understood, on_back, on_new_batch, on_refresh_batch."""

import asyncio
import contextlib

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import (
    _DEFAULT_STATE,
    _is_processed,
    build_batch_keyboard,
    fire_and_forget_batch_render,
    format_batch_text,
    render_batch_list,
)
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher
from libs.config import Settings

logger = structlog.get_logger(__name__)


def create_batch_router() -> Router:
    """Create batch list handler router."""
    router = Router(name="trainee_batch")

    async def _safe_remove_keyboard(message: Message) -> None:
        """Remove keyboard, suppressing ALL Telegram errors.

        Keyboard removal is cosmetic — must never cancel load_batch in TaskGroup.
        """
        with contextlib.suppress(TelegramAPIError):
            await message.edit_reply_markup(reply_markup=None)

    @router.callback_query(TraineeAction.filter(F.action == "understood"))
    @inject
    async def on_understood(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        """User acknowledged onboarding — resume existing or load new batch."""
        assert callback.bot is not None
        assert isinstance(callback.message, Message)
        telegram_id = callback.from_user.id

        last_id = await trainee_session.get_last_contact_id(telegram_id)

        # Parallel: remove keyboard + load batch (independent I/O)
        batch_exhausted = False
        try:
            async with asyncio.TaskGroup() as tg:
                tg.create_task(
                    _safe_remove_keyboard(callback.message),
                    name=f"edit-markup-{telegram_id}",
                )
                load_task = tg.create_task(
                    batch_service.load_batch(telegram_id, last_id),
                    name=f"load-batch-{telegram_id}",
                )
        except* BatchExhaustedError:
            batch_exhausted = True

        if batch_exhausted:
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
            return

        contacts = load_task.result()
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
        kb = build_batch_keyboard(
            batch,
            states,
            flags.all_processed,
            webapp_url=settings.call.webapp_url,
        )
        new_msg = await callback.bot.send_message(
            telegram_id,
            text,
            reply_markup=kb,
        )
        await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
        await trainee_session.track_msg_id(telegram_id, new_msg.message_id)

    @router.callback_query(TraineeAction.filter(F.action == "back"))
    @inject
    async def on_back(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        """Return to batch list from contact card."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        batch = await trainee_session.get_batch(telegram_id)
        msg_id = await trainee_session.get_msg_id(telegram_id)
        if batch is not None and msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            fire_and_forget_batch_render(
                callback.bot,
                telegram_id,
                batch,
                states,
                msg_id,
                trainee_session,
                webapp_url=settings.call.webapp_url,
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
            contacts = await batch_service.release_and_get_batch(
                telegram_id=telegram_id,
                last_contact_id=last_id,
            )
        except BatchExhaustedError:
            callback_answer.text = BatchListTemplates.batch_empty()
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
                webapp_url=settings.call.webapp_url,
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
            contacts = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            callback_answer.text = BatchListTemplates.batch_empty()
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
                webapp_url=settings.call.webapp_url,
            )

    return router
