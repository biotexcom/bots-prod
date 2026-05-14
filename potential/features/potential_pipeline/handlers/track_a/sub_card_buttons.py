"""Single-event sub-card handlers: WAITING_BACK, COKE_BACK."""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from libs.config import Settings
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.services.protocols import CardFetcher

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


def create_period_sub_card_router() -> Router:
    router = Router(name="potential_pipeline_track_a_sub_buttons")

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
