"""Batch handlers — on_understood, on_back, on_new_batch."""

from operator import attrgetter

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import (
    build_batch_keyboard,
    format_batch_text,
    render_batch_list,
)
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher
from libs.models.enums import ManagerRole
from libs.repositories.protocols import ManagerRoleReader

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
        manager_reader: FromDishka[ManagerRoleReader],
    ) -> None:
        """User acknowledged onboarding — load batch and show list."""
        assert callback.bot is not None
        assert isinstance(callback.message, Message)
        telegram_id = callback.from_user.id

        # Remove "Понятно" keyboard from current message
        await callback.message.edit_reply_markup(reply_markup=None)

        # Resume from saved cursor if exists (returning trainee)
        last_id = await trainee_session.get_last_contact_id(telegram_id)
        if last_id is None:
            # New trainee — compute start position from spread
            managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
            managers_sorted = sorted(managers, key=attrgetter("id"))
            manager_index = next(
                i for i, m in enumerate(managers_sorted) if m.telegram_id == telegram_id
            )
            last_id = await batch_service.calc_start_position(
                manager_index=manager_index,
                manager_count=len(managers_sorted),
            )

        try:
            contacts = await batch_service.get_batch(
                telegram_id=telegram_id,
                last_contact_id=last_id,
            )
        except BatchExhaustedError:
            msg_id = await trainee_session.get_msg_id(telegram_id)
            if msg_id is not None:
                await render_batch_list(
                    callback.bot,
                    telegram_id,
                    [],
                    {},
                    msg_id,
                    trainee_session,
                )
            else:
                # msg_id=None (first time, Redis empty) — send new message
                new_msg = await callback.bot.send_message(
                    telegram_id,
                    BatchListTemplates.batch_empty(),
                )
                await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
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
        else:
            # msg_id=None edge case — send new message with batch
            states = await call_state.get_batch_states(telegram_id, batch)
            text, flags = format_batch_text(batch, states)
            kb = build_batch_keyboard(batch, states, flags.all_processed)
            new_msg = await callback.bot.send_message(
                telegram_id, text, reply_markup=kb,
            )
            await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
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
        """Fetch next batch and render."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.get_batch(
                telegram_id=telegram_id,
                last_contact_id=last_id,
            )
        except BatchExhaustedError:
            await callback.answer(
                BatchListTemplates.batch_empty(),
                show_alert=True,
            )
            return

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

    return router
