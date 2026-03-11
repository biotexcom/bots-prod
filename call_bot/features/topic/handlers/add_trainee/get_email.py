"""Step 4: Get email, validate, proceed to password step."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from email_validator import EmailNotValidError, validate_email

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetEmailTemplates, GetPasswordTemplates

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create get-email sub-router."""
    router = Router(name="topic_get_email")

    @router.message(TopicSG.waiting_email)
    async def on_email_entered(
        message: Message,
        state: FSMContext,
    ) -> None:
        """Validate email, proceed to password step."""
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

        await state.update_data(email=email)
        logger.info("email_entered")

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetPasswordTemplates.ask_password(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_password)

    return router
