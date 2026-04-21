"""Onboarding handlers — step-by-step instruction messages."""

import structlog
from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import OnboardingTemplates
from call_bot.repositories.redis_session import RedisTraineeSession

logger = structlog.get_logger(__name__)


def _kb_next() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=OnboardingTemplates.btn_next(),
                    callback_data=TraineeAction(
                        action="next_step",
                    ).pack(),
                ),
            ]
        ]
    )


def _kb_understood() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=OnboardingTemplates.btn_understood(),
                    callback_data=TraineeAction(
                        action="understood",
                    ).pack(),
                ),
            ]
        ]
    )


async def send_onboarding(
    message: Message,
    telegram_id: int,
    trainee_session: RedisTraineeSession,
    *,
    thread_id: int | None = None,
) -> None:
    """Send first onboarding step. Always shows full 3-step flow.

    If `thread_id` is provided (Phase S1b: '📞 Обзвон' topic), messages are
    sent explicitly via `bot.send_message(message_thread_id=...)` so they land
    in the topic, not the root DM.
    """
    assert message.bot is not None
    if thread_id is not None:
        msg = await message.bot.send_message(
            chat_id=telegram_id,
            text=OnboardingTemplates.step_contacts(),
            reply_markup=_kb_next(),
            parse_mode="HTML",
            message_thread_id=thread_id,
        )
    else:
        msg = await message.answer(
            OnboardingTemplates.step_contacts(),
            reply_markup=_kb_next(),
            parse_mode="HTML",
        )
    await trainee_session.save_onboarding_step(telegram_id, 1)
    await trainee_session.save_msg_id(telegram_id, msg.message_id)
    await trainee_session.track_msg_id(telegram_id, msg.message_id)
    logger.info(
        "onboarding_sent",
        telegram_id=telegram_id,
        thread_id=thread_id,
    )


def create_onboarding_router() -> Router:
    """Create onboarding step handler router."""
    router = Router(name="trainee_onboarding")

    @router.callback_query(
        TraineeAction.filter(F.action == "next_step"),
    )
    @inject
    async def on_next_step(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Advance onboarding: step 1→msg_2, step 2→msg_3."""
        assert callback.bot is not None
        assert isinstance(callback.message, Message)
        telegram_id = callback.from_user.id
        step = await trainee_session.get_onboarding_step(telegram_id)

        # Stale click — Redis was flushed, button from old session
        if step is None:
            return

        # Remove keyboard from current message
        await callback.message.edit_reply_markup(reply_markup=None)

        if step == 1:
            msg2 = await callback.message.answer(
                OnboardingTemplates.step_calling(),
                reply_markup=_kb_next(),
                parse_mode="HTML",
            )
            await trainee_session.track_msg_id(telegram_id, msg2.message_id)
            await trainee_session.save_onboarding_step(telegram_id, 2)
        elif step == 2:
            msg3 = await callback.message.answer(
                OnboardingTemplates.step_disposition(),
                reply_markup=_kb_understood(),
                parse_mode="HTML",
            )
            await trainee_session.save_msg_id(telegram_id, msg3.message_id)
            await trainee_session.track_msg_id(telegram_id, msg3.message_id)
            await trainee_session.save_onboarding_step(telegram_id, 3)

        logger.info(
            "onboarding_next_step",
            telegram_id=telegram_id,
            from_step=step,
        )

    return router
