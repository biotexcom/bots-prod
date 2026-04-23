"""Handler: /start — deletes old main message, reconciles, installs main message + reply keyboard.

Phase S5b: onboarding cascade removed. `/start` renders the batch list directly
(or an empty-state placeholder with a 🔄 Обновить button).
"""

import contextlib

import structlog
from aiogram import Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import (
    build_batch_keyboard,
    format_batch_text,
)
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import BatchFetcher
from libs.config import Settings

logger = structlog.get_logger(__name__)


def _empty_batch_content() -> tuple[str, InlineKeyboardMarkup]:
    """Text + inline keyboard for the 'no free contacts' state."""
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
    return BatchListTemplates.batch_no_free_contacts(), kb


def create_start_router() -> Router:
    """Create /start handler router."""
    router = Router(name="trainee_start")

    @router.message(CommandStart())
    @inject
    async def cmd_start(
        message: Message,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        telegram_id = message.from_user.id

        # Delete old main message if present (best-effort).
        old_main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
        if old_main_msg_id is not None:
            with contextlib.suppress(
                TelegramBadRequest, TelegramNotFound, TelegramForbiddenError
            ):
                await message.bot.delete_message(telegram_id, old_main_msg_id)

        # Reconcile + partial reset (keeps last_contact_id for pagination).
        await batch_service.reconcile(telegram_id)
        await trainee_session.reset_keep_cursor(telegram_id)
        await trainee_session.save_current_contact_id(telegram_id, None)

        # Load batch (or empty-state).
        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            text, kb = _empty_batch_content()
            await main_msg.install_initial_keyboard(
                telegram_id, content_text=text, content_kb=kb
            )
            logger.info("trainee_started_empty", telegram_id=telegram_id)
            return

        batch = [c.id for c in contacts]
        last_contact_id = contacts[-1].id
        await trainee_session.save_batch(telegram_id, batch, last_contact_id)
        states = await call_state.get_batch_states(telegram_id, batch)
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(
            batch,
            states,
            flags.all_processed,
            webapp_url=settings.call.webapp_url,
        )
        main_msg_id = await main_msg.install_initial_keyboard(
            telegram_id, content_text=text, content_kb=kb
        )
        logger.info(
            "trainee_started",
            telegram_id=telegram_id,
            main_msg_id=main_msg_id,
            batch_size=len(batch),
        )

    return router
