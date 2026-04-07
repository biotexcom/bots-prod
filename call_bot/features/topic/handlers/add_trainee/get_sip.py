"""Step 6: Get SIP line, validate, save trainee."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetSipTemplates
from libs.common.message_tracker import FSMMessageTracker
from libs.repositories.protocols import ManagerBulkWriter

logger = structlog.get_logger(__name__)

_MIN_LENGTH = 3
_MAX_LENGTH = 10


def create_router() -> Router:
    """Create get-sip sub-router."""
    router = Router(name="topic_get_sip")

    @router.message(TopicSG.waiting_sip)
    @inject
    async def on_sip_entered(
        message: Message,
        state: FSMContext,
        manager_writer: FromDishka[ManagerBulkWriter],
    ) -> None:
        """Validate SIP, read all FSM data, upsert manager."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()

        if (
            not text.isascii()
            or not text.isdigit()
            or len(text) < _MIN_LENGTH
            or len(text) > _MAX_LENGTH
        ):
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetSipTemplates.invalid_sip(),
                message_thread_id=message.message_thread_id,
            )
            return

        # Read all collected data from FSM
        data = await state.get_data()
        telegram_id = data["telegram_id"]
        real_name = data["real_name"]
        pseudonym = data["pseudonym"]
        email = data["email"]
        password = data["password"]

        # Upsert manager with all fields including SIP
        await manager_writer.upsert(
            {
                "telegram_id": telegram_id,
                "pseudonym": pseudonym,
                "real_name": real_name,
                "email": email,
                "unitalk_password": password,
                "sip_line": text,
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
            GetSipTemplates.trainee_saved(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(None)

    return router
