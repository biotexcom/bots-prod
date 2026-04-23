"""/start — delete old main message, reconcile, install main message + reply kb.

Onboarding cascade removed (S5b): `/start` renders the batch list directly
(or an empty-state placeholder with a 🔄 Обновить button).
"""

import structlog
from aiogram import Bot, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import (
    build_batch_keyboard,
    format_batch_text,
)
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import BatchFetcher
from libs.config import Settings

logger = structlog.get_logger(__name__)


def _empty_batch_content() -> tuple[str, InlineKeyboardMarkup]:
    """Text + inline keyboard for the 'no free contacts' state."""
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_refresh_batch(),
                    callback_data=TraineeAction(
                        action="refresh_batch",
                    ).pack(),
                ),
            ],
        ],
    )
    return BatchListTemplates.batch_no_free_contacts(), kb


async def handle_cmd_start(
    *,
    bot: Bot,
    telegram_id: int,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    batch_service: BatchFetcher,
    main_msg: MainMessageService,
    settings: Settings,
) -> None:
    """Extracted for direct test invocation (no Dishka @inject)."""
    old_main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if old_main_msg_id is not None:
        try:
            await bot.delete_message(telegram_id, old_main_msg_id)
        except (
            TelegramBadRequest,
            TelegramNotFound,
            TelegramForbiddenError,
        ) as e:
            logger.debug(
                "old_main_msg_delete_suppressed",
                telegram_id=telegram_id,
                msg_id=old_main_msg_id,
                error=str(e),
            )

    await batch_service.reconcile(telegram_id)
    await trainee_session.clear_batch(telegram_id)
    await trainee_session.save_current_contact_id(telegram_id, None)

    last_id = await trainee_session.get_last_contact_id(telegram_id)
    try:
        contacts = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        text, kb = _empty_batch_content()
        await main_msg.install_initial_keyboard(
            telegram_id, content_text=text, content_kb=kb
        )
        logger.info("trainee_started_empty", telegram_id=telegram_id)
        return

    batch = [c.id for c in contacts]
    last_contact_id = contacts[-1].id
    await trainee_session.save_batch(telegram_id, batch, last_contact_id)
    states = await call_state.get_batch_states(telegram_id, batch)
    text, flags = format_batch_text(batch, states)
    kb = build_batch_keyboard(
        batch,
        states,
        flags.all_processed,
        webapp_url=settings.call.webapp_url,
    )
    main_msg_id = await main_msg.install_initial_keyboard(
        telegram_id, content_text=text, content_kb=kb
    )
    logger.info(
        "trainee_started",
        telegram_id=telegram_id,
        main_msg_id=main_msg_id,
        batch_size=len(batch),
    )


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
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        await handle_cmd_start(
            bot=message.bot,
            telegram_id=message.from_user.id,
            trainee_session=trainee_session,
            call_state=call_state,
            batch_service=batch_service,
            main_msg=main_msg,
            settings=settings,
        )

    return router
