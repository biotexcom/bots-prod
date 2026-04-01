"""Handler: /start — deletes old messages, resets session, delegates to onboarding."""

import contextlib
from itertools import batched

import structlog
from aiogram import Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.handlers.onboarding import send_onboarding
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    """Create /start handler router."""
    router = Router(name="trainee_start")

    @router.message(CommandStart())
    @inject
    async def cmd_start(
        message: Message,
        trainee_session: FromDishka[RedisTraineeSession],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        telegram_id = message.from_user.id

        # Delete old bot messages tracked in Redis
        msg_ids = await trainee_session.get_msg_ids(telegram_id)
        if msg_ids:
            for chunk in batched(msg_ids, 100, strict=False):
                with contextlib.suppress(TelegramAPIError):
                    await message.bot.delete_messages(telegram_id, list(chunk))
            await trainee_session.clear_msg_ids(telegram_id)
            logger.info(
                "old_messages_deleted",
                telegram_id=telegram_id,
                count=len(msg_ids),
            )

        # Reconcile: mark called contacts from Redis (keep assigned)
        await batch_service.reconcile(telegram_id)

        # Partial reset — keep last_contact_id for batch resume
        await trainee_session.reset_keep_cursor(telegram_id)

        # Delegate to onboarding
        await send_onboarding(message, telegram_id, trainee_session)

    return router
