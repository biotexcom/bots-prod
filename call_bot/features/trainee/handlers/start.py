"""Handler: /start — resets session and delegates to onboarding."""

import structlog
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.handlers.onboarding import send_onboarding
from call_bot.repositories.redis_call_state import RedisCallState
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
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        assert message.from_user is not None
        telegram_id = message.from_user.id

        # Reconcile: mark called contacts from Redis, release rest
        await batch_service.reconcile_and_release(telegram_id)

        # Partial reset — keep last_contact_id for batch resume
        await trainee_session.reset_keep_cursor(telegram_id)
        await call_state.reset(telegram_id)

        # Delegate to onboarding (determines new/returning)
        await send_onboarding(message, telegram_id, trainee_session)

    return router
