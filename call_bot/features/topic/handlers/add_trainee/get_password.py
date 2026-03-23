"""Step 5: Get password, validate, transition to SIP entry."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetPasswordTemplates, GetSipTemplates
from libs.common.message_tracker import FSMMessageTracker

logger = structlog.get_logger(__name__)

_MIN_LENGTH = 4
_MAX_LENGTH = 100


def create_router() -> Router:
    """Create get-password sub-router."""
    router = Router(name="topic_get_password")

    @router.message(TopicSG.waiting_password)
    async def on_password_entered(
        message: Message,
        state: FSMContext,
    ) -> None:
        """Validate password, save to FSM, ask for SIP."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()

        if len(text) < _MIN_LENGTH or len(text) > _MAX_LENGTH:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetPasswordTemplates.invalid_password(),
                message_thread_id=message.message_thread_id,
            )
            return

        await state.update_data(password=text)

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetSipTemplates.ask_sip(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_sip)

    return router
