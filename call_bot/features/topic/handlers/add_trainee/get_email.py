"""Step 4: Get email, validate, save trainee."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject
from email_validator import EmailNotValidError, validate_email

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetEmailTemplates
from call_bot.repositories.protocols import ManagerBulkWriter

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create get-email sub-router."""
    router = Router(name="topic_get_email")

    @router.message(TopicSG.waiting_email)
    @inject
    async def on_email_entered(
        message: Message,
        state: FSMContext,
        manager_writer: FromDishka[ManagerBulkWriter],
    ) -> None:
        """Validate email, read all FSM data, upsert manager."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()

        try:
            result = validate_email(text, check_deliverability=False)
            email = result.normalized
        except EmailNotValidError:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetEmailTemplates.invalid_email(),
                message_thread_id=message.message_thread_id,
            )
            return

        # Read all collected data from FSM
        data = await state.get_data()
        telegram_id = data["telegram_id"]
        real_name = data["real_name"]
        pseudonym = data["pseudonym"]

        # Upsert manager
        await manager_writer.upsert(
            {
                "telegram_id": telegram_id,
                "name": pseudonym,
                "real_name": real_name,
                "email": email,
                "role": "trainee",
                "is_active": True,
            }
        )

        logger.info(
            "trainee_saved",
            telegram_id=telegram_id,
            pseudonym=pseudonym,
        )

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetEmailTemplates.trainee_saved(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(None)

    return router
