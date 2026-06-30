"""Batch handlers — on_back + the merged on_next_batch.

Phase S5b: onboarding removed. on_understood handler dropped (no more
"Понял" button). `/start` installs the main message directly with the
batch keyboard attached. The former on_new_batch + on_refresh_batch are
merged into one on_next_batch that dispatches on list state.
"""

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.call_bot.errors import BatchExhaustedError
from apps.call_bot.features.trainee.call_state_view import is_processed
from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.features.trainee.gate_recompute import fire_and_forget_recompute
from apps.call_bot.features.trainee.render_batch import (
    _DEFAULT_STATE,
    fire_and_forget_batch_render,
    render_batch_list,
)
from apps.call_bot.features.trainee.templates import BatchListTemplates
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.batch_service import BatchService
from apps.call_bot.services.lock_sweep import make_obzvon_rerender
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import BatchFetcher
from libs.core.config import Settings
from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)


async def handle_on_back(
    *,
    bot: Bot,
    telegram_id: int,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    main_msg: MainMessageService,
    settings: Settings,
    gate: ObzvonGateReader,
) -> None:
    """Return to the batch list from a card. Clears the card pointer and
    resets the tab block to blue (S60). Reads the cached obzvon-lock flag so the
    list renders red when locked, and self-heals the flag in the background.
    Extracted for direct test invocation."""
    await trainee_session.save_current_contact_id(telegram_id, None)
    await main_msg.sync_obzvon_anchor(telegram_id)  # card closed → blue

    locked = await gate.is_obzvon_locked(telegram_id)
    batch = await trainee_session.get_batch(telegram_id)
    main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if batch is not None and main_msg_id is not None:
        states = await call_state.get_batch_states(telegram_id, batch)
        fresh = await trainee_session.get_batch_ad_fresh(telegram_id)
        fire_and_forget_batch_render(
            bot,
            telegram_id,
            batch,
            states,
            main_msg_id,
            webapp_url=settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh),
            locked=locked,
        )
    rerender = make_obzvon_rerender(
        bot=bot, session=trainee_session, call_state=call_state, settings=settings
    )
    fire_and_forget_recompute(gate, telegram_id, rerender)
    logger.info("obzvon_back_to_list_unblocked", telegram_id=telegram_id)


async def handle_next_batch(
    *,
    bot: Bot,
    telegram_id: int,
    callback_answer: CallbackAnswer,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    batch_service: BatchFetcher,
    webapp_url: str,
    gate: ObzvonGateReader,
) -> None:
    """Single merged batch button. Dispatch on list state.

    - obzvon locked by the potential-roster gate → toast, no change;
    - some contacts still unprocessed → toast, no change;
    - all processed → release the old batch + assign a fresh one;
    - empty → load a batch (→ toast if still exhausted).
    Extracted for direct test invocation.
    """
    if await gate.is_obzvon_locked(telegram_id):
        callback_answer.text = BatchListTemplates.obzvon_locked()
        logger.info(
            "obzvon_lock_blocked", telegram_id=telegram_id, surface="next_batch"
        )
        return

    logger.info("next_batch_started", telegram_id=telegram_id)
    batch = await trainee_session.get_batch(telegram_id)

    # State 1: some contacts still unprocessed → toast, no change.
    if batch:
        states = await call_state.get_batch_states(telegram_id, batch)
        if not all(is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch):
            callback_answer.text = BatchListTemplates.must_process_all_first()
            # Part C: dedicated blocked event (mirror of obzvon_lock_blocked,
            # design §13) — the press released NOTHING; the red button stays
            # until every rendered contact has an итог (design §12).
            logger.info("next_batch_blocked", telegram_id=telegram_id)
            return

    last_id = await trainee_session.get_last_contact_id(telegram_id)
    is_release = bool(batch)  # all-processed → release; empty → load
    try:
        if is_release:
            result = await batch_service.release_and_get_batch(
                telegram_id=telegram_id, last_contact_id=last_id
            )
        else:
            result = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        callback_answer.text = BatchListTemplates.batch_empty()
        logger.info(
            "next_batch_completed", telegram_id=telegram_id, branch="still_empty"
        )
        return

    if is_release:
        await call_state.reset(telegram_id)  # old batch processed → clear states
    new_batch, fresh_ids = await BatchService.persist_batch_result(
        trainee_session, telegram_id, result
    )
    main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if main_msg_id is not None:
        states = await call_state.get_batch_states(telegram_id, new_batch)
        await render_batch_list(
            bot,
            telegram_id,
            new_batch,
            states,
            main_msg_id,
            webapp_url=webapp_url,
            fresh_ad_ids=fresh_ids,
        )
    logger.info(
        "next_batch_completed",
        telegram_id=telegram_id,
        branch="released_new" if is_release else "loaded",
        batch_size=len(new_batch),
    )


def create_batch_router() -> Router:
    """Create batch list handler router."""
    router = Router(name="trainee_batch")

    @router.callback_query(TraineeAction.filter(F.action == "back"))
    @inject
    async def on_back(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
        gate: FromDishka[ObzvonGateReader],
    ) -> None:
        """Return to batch list from contact card."""
        assert callback.bot is not None
        await handle_on_back(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            trainee_session=trainee_session,
            call_state=call_state,
            main_msg=main_msg,
            settings=settings,
            gate=gate,
        )

    @router.callback_query(TraineeAction.filter(F.action == "next_batch"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_next_batch(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        settings: FromDishka[Settings],
        gate: FromDishka[ObzvonGateReader],
    ) -> None:
        """Single merged batch button — dispatch on list state."""
        assert callback.bot is not None
        await handle_next_batch(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            callback_answer=callback_answer,
            trainee_session=trainee_session,
            call_state=call_state,
            batch_service=batch_service,
            webapp_url=settings.call.webapp_url,
            gate=gate,
        )

    return router
