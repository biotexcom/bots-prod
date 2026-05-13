"""Single-event sub-card handlers: WAITING_BACK, COKE_BACK, WAITING_START_COKE."""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from libs.common.time import business_today
from libs.config import Settings
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.services.protocols import CardFetcher, PeriodWaitingCompleter

logger = structlog.get_logger(__name__)


async def handle_back_to_main(
    callback: CallbackQuery,
    callback_data: PeriodSub,
    *,
    card_fetcher: CardFetcher,
    log_event: str,
    settings: Settings,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    # PM-S6-0b: contact_id comes from callback_data (FSM may be cleared by a
    # prior SAVE flow on the same card).
    contact_id = callback_data.contact_id
    msg_id = callback.message.message_id
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    fire_and_forget_card_render(
        callback.bot,
        telegram_id,
        card,
        msg_id=msg_id,
        webapp_url=settings.call.webapp_url,
    )
    logger.info(log_event, telegram_id=telegram_id, contact_id=contact_id)


async def handle_period_started(
    callback: CallbackQuery,
    callback_data: PeriodSub,
    *,
    completer: PeriodWaitingCompleter,
    card_fetcher: CardFetcher,
    settings: Settings,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id
    msg_id = callback.message.message_id
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    prev = card.track_a.waiting_event_id
    if prev is None:
        logger.warning(
            "period_started_no_active_waiting",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        fire_and_forget_card_render(
            callback.bot,
            telegram_id,
            card,
            msg_id=msg_id,
            webapp_url=settings.call.webapp_url,
        )
        return
    await completer.complete_period_waiting(
        contact_id=contact_id,
        telegram_id=telegram_id,
        previous_waiting_event_id=prev,
        period_date=card.track_a.expected or business_today(),
    )
    card2 = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    fire_and_forget_card_render(
        callback.bot,
        telegram_id,
        card2,
        msg_id=msg_id,
        webapp_url=settings.call.webapp_url,
    )
    logger.info(
        "period_started_direct",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


def create_period_sub_card_router() -> Router:
    router = Router(name="potential_pipeline_track_a_sub_buttons")

    @router.callback_query(
        PeriodSub.filter(F.action == PeriodSubAction.WAITING_START_COKE)
    )
    @inject
    async def _period_started(
        callback: CallbackQuery,
        callback_data: PeriodSub,
        completer: FromDishka[PeriodWaitingCompleter],
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_period_started(
            callback,
            callback_data,
            completer=completer,
            card_fetcher=card_fetcher,
            settings=settings,
        )

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.WAITING_BACK))
    @inject
    async def _waiting_back(
        callback: CallbackQuery,
        callback_data: PeriodSub,
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_back_to_main(
            callback,
            callback_data,
            card_fetcher=card_fetcher,
            log_event="track_a_back_to_main_from_waiting",
            settings=settings,
        )

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.COKE_BACK))
    @inject
    async def _coke_back(
        callback: CallbackQuery,
        callback_data: PeriodSub,
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_back_to_main(
            callback,
            callback_data,
            card_fetcher=card_fetcher,
            log_event="track_a_back_to_main_from_coke",
            settings=settings,
        )

    return router
