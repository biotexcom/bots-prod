"""Handler: /start — deletes old messages, resets session, delegates to onboarding.

Phase S1b additions:
- Ensure '📞 Обзвон' topic exists and cache thread_id.
- Send onboarding into that thread.
- Ensure '⭐ Потенциальные' topic if trainee already has pipeline candidates.
"""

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
from libs.telegram.protocols import CallTopicEnsurer, PotentialTopicEnsurer
from selection.errors import TopicCreationError
from selection.repositories.protocols import ContactSelectionReader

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
        call_topic: FromDishka[CallTopicEnsurer],
        potential_topic: FromDishka[PotentialTopicEnsurer],
        contact_reader: FromDishka[ContactSelectionReader],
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

        # Phase S1b: ensure '📞 Обзвон' topic (create if missing, reuse otherwise).
        # If topic creation fails after retries — TopicCreationError propagates and
        # the handler aborts. User /start retry creates the topic then.
        thread_id = await call_topic.ensure_call_topic(telegram_id)

        # Delegate to onboarding inside the topic thread.
        await send_onboarding(
            message,
            telegram_id,
            trainee_session,
            thread_id=thread_id,
        )

        # Phase S1b: recover '⭐ Потенциальные' topic if the trainee has active
        # pipeline candidates (migration backfill or existing work).
        if await contact_reader.has_candidates_in_pipeline(telegram_id):
            try:
                await potential_topic.ensure_potential_topic(telegram_id)
            except TopicCreationError as exc:
                logger.warning(
                    "topic_create_deferred",
                    telegram_id=telegram_id,
                    error=str(exc),
                )

    return router
