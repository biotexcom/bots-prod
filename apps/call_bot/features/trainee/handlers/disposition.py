"""Disposition handler — on_disposition callback."""

from __future__ import annotations

from copy import replace

import structlog
from aiogram import F, Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.call_bot.errors import ContactNotFoundError, PipelineEntryWriteError
from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.features.trainee.render_card import fire_and_forget_render
from apps.call_bot.features.trainee.templates.disposition import DispositionTemplates
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.protocols import CardDataFetcher, DispositionApplier
from libs.core.config import Settings

logger = structlog.get_logger(__name__)


async def _on_disposition(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    callback_answer: CallbackAnswer,
    disposition_service: DispositionApplier,
    card_fetcher: CardDataFetcher,
    call_state: RedisCallState,
    settings: Settings,
) -> None:
    """Handle disposition button click (module-level for direct test invocation)."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    assert callback_data.value is not None

    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id
    disposition = callback_data.value

    _not_found = False
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except* ContactNotFoundError:
        _not_found = True
    if _not_found:
        return

    state = data.call_state
    try:
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )
    except PipelineEntryWriteError:
        # No silent bot failure (logging.md §5): surface a bilingual toast and
        # logger.exception so TelegramErrorHandler forwards it to the topic. The
        # whole status+event+marker txn rolled back — nothing half-written.
        callback_answer.text = DispositionTemplates.pipeline_error()
        callback_answer.show_alert = True
        logger.exception(
            "pipeline_entry_failed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
        )
        return

    # Mirror итог into Redis synchronously so the batch list AND the card render
    # готово + colour from Redis only (no DB read in render). DB write already
    # committed.
    await call_state.set_disposition(telegram_id, contact_id, disposition)

    # Patch the call_state copy (not contact): the card reads the итог from
    # call_state.disposition via selected_disposition(), so the immediate
    # post-итог render must carry it there to show готово before the next fetch.
    patched_state = replace(data.call_state, disposition=disposition)
    fresh_data = replace(data, call_state=patched_state)

    fire_and_forget_render(
        callback.bot,
        telegram_id,
        fresh_data,
        webapp_url=settings.call.webapp_url,
    )


async def _on_disp_ask(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    card_fetcher: CardDataFetcher,
    call_state: RedisCallState,
    settings: Settings,
) -> None:
    """Itog tap → stage pending + redraw as confirm card. ZERO DB writes."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    assert callback_data.value is not None

    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id
    disposition = callback_data.value

    _not_found = False
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except* ContactNotFoundError:
        _not_found = True
    if _not_found:
        return

    await call_state.set_pending_disposition(
        telegram_id, contact_id, disposition.value
    )
    logger.info(
        "disposition_confirm_shown",
        telegram_id=telegram_id,
        contact_id=contact_id,
        disposition=disposition.value,
    )

    # Instant confirm render — patch the blob copy (same pattern as post-итог).
    patched_state = replace(data.call_state, pending_disposition=disposition.value)
    fire_and_forget_render(
        callback.bot,
        telegram_id,
        replace(data, call_state=patched_state),
        webapp_url=settings.call.webapp_url,
    )


async def _on_disp_back(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    card_fetcher: CardDataFetcher,
    call_state: RedisCallState,
    settings: Settings,
) -> None:
    """◀ Нет on the confirm card → clear pending + redraw the buttons card."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None

    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id

    _not_found = False
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except* ContactNotFoundError:
        _not_found = True
    if _not_found:
        return

    await call_state.set_pending_disposition(telegram_id, contact_id, None)
    logger.info(
        "disposition_confirm_cancelled",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )

    patched_state = replace(data.call_state, pending_disposition=None)
    fire_and_forget_render(
        callback.bot,
        telegram_id,
        replace(data, call_state=patched_state),
        webapp_url=settings.call.webapp_url,
    )


def create_disposition_router() -> Router:
    """Create disposition handler router."""
    router = Router(name="trainee_disposition")

    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        disposition_service: FromDishka[DispositionApplier],
        card_fetcher: FromDishka[CardDataFetcher],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        await _on_disposition(
            callback,
            callback_data,
            callback_answer,
            disposition_service,
            card_fetcher,
            call_state,
            settings,
        )

    @router.callback_query(TraineeAction.filter(F.action == "disp_ask"))
    @inject
    async def on_disp_ask(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        card_fetcher: FromDishka[CardDataFetcher],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        await _on_disp_ask(callback, callback_data, card_fetcher, call_state, settings)

    @router.callback_query(TraineeAction.filter(F.action == "disp_back"))
    @inject
    async def on_disp_back(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        card_fetcher: FromDishka[CardDataFetcher],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        await _on_disp_back(
            callback, callback_data, card_fetcher, call_state, settings
        )

    return router
