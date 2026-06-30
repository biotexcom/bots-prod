"""Track C sub-card "Назад" handler -- re-render main card."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.services.protocols import CardFetcher
from libs.core.config import Settings

logger = structlog.get_logger(__name__)


async def _re_render_main(
    cb: CallbackQuery,
    callback_data: TrackCSub,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: Settings,
    *,
    log_event: str,
) -> None:
    assert cb.from_user is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    # PM-S6-0b: contact_id comes from callback_data (FSM may be cleared by a
    # prior SAVE flow on the same card).
    contact_id = callback_data.contact_id
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    fire_and_forget_card_render(
        bot,
        telegram_id,
        card,
        msg_id=cb.message.message_id,
        webapp_url=settings.call.webapp_url or "",
    )
    logger.info(log_event, telegram_id=telegram_id, contact_id=contact_id)


def create_sub_card_buttons_track_c_router() -> Router:
    parent = Router(name="track_c_sub_card_buttons")

    @parent.callback_query(
        TrackCSub.filter(F.action == TrackCSubAction.OTHER_BACK),
    )
    @inject
    async def other_back(
        cb: CallbackQuery,
        callback_data: TrackCSub,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        await _re_render_main(
            cb,
            callback_data,
            card_fetcher,
            bot,
            settings,
            log_event="track_c_other_back",
        )

    return parent


__all__ = ["create_sub_card_buttons_track_c_router"]
