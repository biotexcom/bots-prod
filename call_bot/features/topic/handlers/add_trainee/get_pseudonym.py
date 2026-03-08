"""Step 3: Get pseudonym (display name) for trainee."""

import re

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetEmailTemplates, GetPseudonymTemplates

logger = structlog.get_logger(__name__)

_MIN_LENGTH = 3
_MAX_LENGTH = 50
_PATTERN = re.compile(r"^[a-zA-Zа-яА-ЯёЁ0-9\s\-]{3,50}$")


def create_router() -> Router:
    """Create get-pseudonym sub-router."""
    router = Router(name="topic_get_pseudonym")

    @router.message(TopicSG.waiting_pseudonym)
    async def on_pseudonym_entered(
        message: Message,
        state: FSMContext,
    ) -> None:
        """Validate pseudonym length, proceed to email."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()
        if not _PATTERN.fullmatch(text):
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetPseudonymTemplates.invalid_pseudonym(),
                message_thread_id=message.message_thread_id,
            )
            return

        await state.update_data(pseudonym=text)
        logger.info("pseudonym_entered", pseudonym=text)

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetEmailTemplates.ask_email(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_email)

    return router
