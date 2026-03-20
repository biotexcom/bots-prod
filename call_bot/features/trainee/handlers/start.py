"""Handler: /start — resets session and sends onboarding."""

import structlog
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.common.active_pollers import cancel_poller, get_active_pollers
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import AccessTemplates, OnboardingTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    """Create /start handler router."""
    router = Router(name="trainee_start")

    @router.message(CommandStart())
    @inject
    async def cmd_start(
        message: Message,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
    ) -> None:
        assert message.from_user is not None
        telegram_id = message.from_user.id

        # Guard: active call protection
        if await call_state.has_active_call(telegram_id):
            logger.info("start_blocked_active_call", telegram_id=telegram_id)
            await message.answer(AccessTemplates.start_blocked())
            return

        # Cancel stale pollers for this user
        for cid, info in list(get_active_pollers().items()):
            if info.telegram_id == telegram_id:
                cancel_poller(cid)

        # Full reset
        await session.reset(telegram_id)
        await call_state.reset(telegram_id)

        # Message 1: instruction (stays permanently)
        await message.answer(OnboardingTemplates.help_instruction())

        # Message 2: "Understood" button (will be edited -> batch -> card)
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text=OnboardingTemplates.btn_understood(),
                callback_data=TraineeAction(action="understood").pack(),
            ),
        ]])
        msg = await message.answer(
            OnboardingTemplates.ready_prompt(),
            reply_markup=kb,
        )
        # Save msg_id of message 2 — this is the message that gets edited
        await session.save_msg_id(telegram_id, msg.message_id)
        logger.info("start_onboarding_sent", telegram_id=telegram_id)

    return router
