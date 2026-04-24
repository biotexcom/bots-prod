"""/start — drain legacy + batch-delete tracked msgs + install fresh main (S5c).

Pre-flight steps:
1. drain_legacy_keyboard_anchor (one-shot S5b → S5c migration). If the legacy
   field was set, also send a one-shot ReplyKeyboardRemove to wipe the
   persistent reply-keyboard residue (PM-S5c-3).
2. batch-delete every previously-tracked bot message via bot.delete_messages
   in chunks of 100 (Bot API ≥ 6.7).
3. clear_cleanup_msg_ids in Redis.

Then standard reconcile → reset_keep_cursor → load_batch → install_main.
"""

from __future__ import annotations

from itertools import batched
from typing import Final

import structlog
from aiogram import Bot, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNotFound,
)
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardRemove,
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

# Bot API deleteMessages cap.
_CLEANUP_CHUNK: Final[int] = 100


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


async def _batch_delete(
    bot: Bot,
    telegram_id: int,
    ids: list[int],
) -> None:
    """Chunked deletion of tracked bot messages.

    PM-S5c-5: TelegramForbiddenError NOT caught — propagates to global
    @dp.errors handler so the trainee can be marked inactive.
    """
    for chunk in batched(ids, _CLEANUP_CHUNK, strict=False):
        try:
            await bot.delete_messages(telegram_id, list(chunk))
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug(
                "cleanup_chunk_suppressed",
                telegram_id=telegram_id,
                chunk_size=len(chunk),
                error=str(e),
            )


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
    # 1. Drain S5b → S5c legacy anchor field (one-shot migration). The legacy
    # message id is processed AFTER batch-delete so the wipe-keyboard message
    # we send below is not erased in the same /start cycle.
    legacy_anchor = await trainee_session.drain_legacy_keyboard_anchor(telegram_id)

    # 2. Batch-delete every tracked bot message from the PREVIOUS /start cycle.
    cleanup_ids = await trainee_session.get_cleanup_msg_ids(telegram_id)
    if cleanup_ids:
        await _batch_delete(bot, telegram_id, cleanup_ids)
    await trainee_session.clear_cleanup_msg_ids(telegram_id)

    # 3. PM-S5c-3: if the trainee had S5b reply-keyboard, wipe it now (after
    # cleanup) so the wipe message survives this /start cycle and is removed
    # by the NEXT /start.
    if legacy_anchor is not None:
        try:
            await bot.delete_message(telegram_id, legacy_anchor)
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug(
                "legacy_anchor_delete_suppressed",
                telegram_id=telegram_id,
                msg_id=legacy_anchor,
                error=str(e),
            )
        wipe = await bot.send_message(
            telegram_id,
            " ",
            reply_markup=ReplyKeyboardRemove(remove_keyboard=True),
        )
        await trainee_session.track_cleanup_msg_id(telegram_id, wipe.message_id)

    # 4. Reconcile + reset cursor + clear current contact (S5b semantics).
    await batch_service.reconcile(telegram_id)
    await trainee_session.clear_batch(telegram_id)
    await trainee_session.save_current_contact_id(telegram_id, None)

    # 5. Load batch + render either content or empty placeholder.
    last_id = await trainee_session.get_last_contact_id(telegram_id)
    try:
        contacts = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        text, kb = _empty_batch_content()
        await main_msg.install_main(
            telegram_id,
            content_text=text,
            content_kb=kb,
        )
        logger.info("trainee_started_empty", telegram_id=telegram_id)
        return

    batch = [c.id for c in contacts]
    last_contact_id = contacts[-1].id
    await trainee_session.save_batch(telegram_id, batch, last_contact_id)
    states = await call_state.get_batch_states(telegram_id, batch)
    text, flags_ = format_batch_text(batch, states)
    kb = build_batch_keyboard(
        batch,
        states,
        flags_.all_processed,
        webapp_url=settings.call.webapp_url,
    )
    anchor_id, main_id = await main_msg.install_main(
        telegram_id,
        content_text=text,
        content_kb=kb,
    )
    logger.info(
        "trainee_started",
        telegram_id=telegram_id,
        anchor_msg_id=anchor_id,
        main_msg_id=main_id,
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
