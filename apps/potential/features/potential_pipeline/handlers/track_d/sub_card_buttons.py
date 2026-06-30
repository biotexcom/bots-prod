"""Track D back-button handlers: DIF_BACK and FLY_BACK → re-render main card."""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from apps.potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.services.protocols import CardFetcher
from libs.core.config import Settings

logger = structlog.get_logger(__name__)


async def handle_track_d_back(
    callback: CallbackQuery,
    callback_data: TrackDSub,
    *,
    card_fetcher: CardFetcher,
    log_event: str,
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
    fire_and_forget_card_render(
        callback.bot,
        telegram_id,
        card,
        msg_id=msg_id,
        webapp_url=settings.call.webapp_url,
    )
    logger.info(log_event, telegram_id=telegram_id, contact_id=contact_id)


def create_track_d_sub_card_router() -> Router:
    router = Router(name="potential_pipeline_track_d_sub_buttons")

    @router.callback_query(TrackDSub.filter(F.action == TrackDSubAction.DIF_BACK))
    @inject
    async def _dif_back(
        callback: CallbackQuery,
        callback_data: TrackDSub,
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_track_d_back(
            callback,
            callback_data,
            card_fetcher=card_fetcher,
            log_event="track_d_back_from_dif",
            settings=settings,
        )

    @router.callback_query(TrackDSub.filter(F.action == TrackDSubAction.FLY_BACK))
    @inject
    async def _fly_back(
        callback: CallbackQuery,
        callback_data: TrackDSub,
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_track_d_back(
            callback,
            callback_data,
            card_fetcher=card_fetcher,
            log_event="track_d_back_from_final_new",
            settings=settings,
        )

    return router


__all__ = ["create_track_d_sub_card_router", "handle_track_d_back"]
