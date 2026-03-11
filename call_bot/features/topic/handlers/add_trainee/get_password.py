"""Step 5: Get password, validate, save trainee."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetPasswordTemplates
from call_bot.repositories.protocols import ManagerBulkWriter

logger = structlog.get_logger(__name__)

_MIN_LENGTH = 4
_MAX_LENGTH = 100


def create_router() -> Router:
    """Create get-password sub-router."""
    router = Router(name="topic_get_password")

    @router.message(TopicSG.waiting_password)
    @inject
    async def on_password_entered(
        message: Message,
        state: FSMContext,
        manager_writer: FromDishka[ManagerBulkWriter],
    ) -> None:
        """Validate password, read all FSM data, upsert manager."""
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

        # Read all collected data from FSM
        data = await state.get_data()
        telegram_id = data["telegram_id"]
        real_name = data["real_name"]
        pseudonym = data["pseudonym"]
        email = data["email"]

        # Upsert manager with password
        await manager_writer.upsert(
            {
                "telegram_id": telegram_id,
                "name": pseudonym,
                "real_name": real_name,
                "email": email,
                "password": text,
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
            GetPasswordTemplates.trainee_saved(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(None)

    return router
