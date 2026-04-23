"""Track B sub-card "Назад" handlers (re-render main card)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


async def _re_render_main(
    cb: CallbackQuery,
    state: FSMContext,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: Settings,
    *,
    log_event: str,
) -> None:
    assert cb.from_user is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    data = await state.get_data()
    contact_id = int(data.get("contact_id", 0))
    if contact_id == 0:
        logger.warning(
            "track_b_back_no_contact_id",
            telegram_id=telegram_id,
            log_event=log_event,
        )
        return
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


def create_sub_card_buttons_track_b_router() -> Router:
    parent = Router(name="track_b_sub_card_buttons")

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.WAITING_BACK),
    )
    @inject
    async def waiting_back(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        await _re_render_main(
            cb,
            state,
            card_fetcher,
            bot,
            settings,
            log_event="track_b_waiting_back",
        )

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.RESULT_BACK),
    )
    @inject
    async def result_back(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        await _re_render_main(
            cb,
            state,
            card_fetcher,
            bot,
            settings,
            log_event="track_b_result_back",
        )

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_BACK),
    )
    @inject
    async def treatment_back(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        await _re_render_main(
            cb,
            state,
            card_fetcher,
            bot,
            settings,
            log_event="track_b_treatment_back",
        )

    return parent


__all__ = ["create_sub_card_buttons_track_b_router"]
